using System;
using System.Collections;
using System.Collections.Generic;
using UnityEngine;

namespace NizamEQanoon.Unity
{
    // Coordinates presentation only; it never interprets legal text or advances simulation state.
    public sealed class CourtroomEventDispatcher : MonoBehaviour
    {
        private CourtroomSimulation simulation;
        private CourtroomAnimationController animationController;
        private CourtroomCameraController cameraController;
        private CourtroomPresentation dialogue;
        private CourtroomPlayerMovementController playerMovement;
        private CourtroomChoreographyController choreography;

        public event Action<CourtroomEvent> Dispatched;
        public event Action<string> PlayerSeated;
        /// <summary>The hearing says whose part the player takes (D-429).</summary>
        public void SeatPlayer(string characterId) => PlayerSeated?.Invoke(characterId);

        public void Initialize(CourtroomSimulation value, CourtroomAnimationController animations, CourtroomCameraController camera, CourtroomPresentation presentation)
        {
            simulation = value;
            animationController = animations;
            cameraController = camera;
            dialogue = presentation;
            simulation.EventRaised += Dispatch;
        }
        public void SetPlayerMovement(CourtroomPlayerMovementController value) => playerMovement = value;
        public void SetChoreography(CourtroomChoreographyController value) => choreography = value;

        private void OnDestroy() { if (simulation != null) simulation.EventRaised -= Dispatch; }

        // D-410: where counsel stand depends on the stage: at their place, in the well for cross, at the rostrum to close.
        public string Stage { get; set; }
        public string ExaminationPhase { get; set; }
        private bool Closing => Stage == "closing";
        private bool accusedOnFeet;
        /// <summary>The accused stands, clear of his chair, while the Court examines him under CrPC s.342 (D-414), and sits
        /// again when the examination ends; the beat comes from the service.</summary>
        private void StageAccused(CourtroomEvent courtroomEvent)
        {
            var examined = courtroomEvent.metadata != null && courtroomEvent.metadata.TryGetValue("beat", out var beat) && beat == "statement_342";
            if (examined == accusedOnFeet) return;
            accusedOnFeet = examined;
            animationController.Move(CourtroomCharacterIds.Accused, examined ? CourtroomPositionId.AccusedStanding : CourtroomPositionId.AccusedSeat,
                examined ? CourtroomAnimationAction.Stand : CourtroomAnimationAction.Sit);
        }
        // ---- the witnesses, each in turn (D-429) -------------------------------------------------------------------
        private readonly Dictionary<string, CourtroomCharacterController> witnesses = new Dictionary<string, CourtroomCharacterController>();
        private string inBox = CourtroomCharacterIds.Witness;
        public void SetWitnesses(IEnumerable<CourtroomCharacterController> values) { foreach (var value in values) if (value != null && CourtroomCharacterIds.IsWitness(value.CharacterId)) witnesses[value.CharacterId] = value; }
        public bool WitnessWalking => witnesses.TryGetValue(inBox ?? string.Empty, out var walking) && walking.IsMoving;

        private void CallWitness(string id)
        {
            foreach (var pair in witnesses) if (pair.Key != id && pair.Value.gameObject.activeSelf) Leave(pair.Value); // witnesses not under examination wait outside the court
            inBox = id;
            if (!witnesses.TryGetValue(id, out var called)) { animationController.Move(id, CourtroomPositionId.WitnessStand, CourtroomAnimationAction.Stand); return; }
            if (!called.gameObject.activeSelf) { called.gameObject.SetActive(true); called.SetNavigationEnabled(true); called.PlaceAt(new Vector3(1.15f, 0f, -3.9f)); }
            called.MoveTo(CourtroomPositionId.WitnessStand, CourtroomAnimationAction.Stand);
            cameraController.SetWitness(called.transform);
        }
        private void ReturnWitness(string id)
        {
            if (id == CourtroomCharacterIds.Witness || !witnesses.TryGetValue(id, out var done)) { animationController.Move(id, CourtroomPositionId.WitnessSeat, CourtroomAnimationAction.Sit); return; }
            Leave(done);
        }
        private void Leave(CourtroomCharacterController who) { if (isActiveAndEnabled) StartCoroutine(WalkOut(who)); else who.gameObject.SetActive(false); }
        private IEnumerator WalkOut(CourtroomCharacterController who)
        {
            who.MoveToWorld(new Vector3(.9f, 0f, -6.4f));
            yield return null;
            for (var waited = 0f; waited < 12f && who.IsMoving; waited += Time.deltaTime) yield return null;
            if (who.CharacterId != inBox || Stage == "complete") who.gameObject.SetActive(false);
        }
        /// <summary>A hearing resumed: the witness under examination in the box, the first witness seated if not yet called, the rest outside.</summary>
        public void SettleWitnesses(TrialState state)
        {
            var examined = state.witness_state == "under_examination" ? string.IsNullOrEmpty(state.witness_id) ? CourtroomCharacterIds.Witness : state.witness_id : null;
            foreach (var pair in witnesses)
            {
                var waitsInCourt = pair.Key == CourtroomCharacterIds.Witness && (examined == null || examined == pair.Key);
                pair.Value.gameObject.SetActive(pair.Key == examined || waitsInCourt);
                if (pair.Key == examined) { pair.Value.SettleAtPosition(CourtroomPositionId.WitnessStand); cameraController.SetWitness(pair.Value.transform); inBox = examined; }
                else if (waitsInCourt) pair.Value.SettleAtPosition(CourtroomPositionId.WitnessSeat);
            }
        }

        private CourtroomPositionId AdvocatePlace(string speakerId)
        {
            if (Closing) return CourtroomPositionId.Rostrum;
            if (speakerId == CourtroomCharacterIds.Defence) return Stage == "examination" && ExaminationPhase == "cross" ? CourtroomPositionId.CrossExamination : CourtroomPositionId.DefenceStanding;
            return CourtroomPositionId.ProsecutorStanding;
        }
        private static CourtroomPositionId OwnPlace(string speakerId) => speakerId == CourtroomCharacterIds.Defence ? CourtroomPositionId.DefenceStanding : CourtroomPositionId.ProsecutorStanding;
        private static string Opponent(string speakerId) => speakerId == CourtroomCharacterIds.Defence ? CourtroomCharacterIds.Prosecution : CourtroomCharacterIds.Defence;

        // Counsel not examining step back: State counsel to their desk while the defence cross-examines (he would
        // otherwise stand between counsel and the witness), the defence back to their place when the State has the witness.
        private void ClearTheLine(string speakerId)
        {
            if (Closing) return;
            if (speakerId == CourtroomCharacterIds.Defence && AdvocatePlace(speakerId) == CourtroomPositionId.CrossExamination)
                animationController.MoveIfElsewhere(CourtroomCharacterIds.Prosecution, CourtroomPositionId.ProsecutorSeat, CourtroomAnimationAction.Listen);
            else if (speakerId == CourtroomCharacterIds.Prosecution)
                animationController.MoveIfElsewhere(CourtroomCharacterIds.Defence, CourtroomPositionId.DefenceStanding, CourtroomAnimationAction.Listen);
        }

        // The judge looks at whoever is speaking, and while he speaks himself at the advocate or witness last heard.
        private string lastHeard = CourtroomCharacterIds.Defence;
        private void DirectJudgesGaze(CourtroomEvent courtroomEvent)
        {
            var speaker = courtroomEvent.speakerId;
            if (string.IsNullOrEmpty(speaker) || courtroomEvent.type == CourtroomEventType.SystemNotice) return;
            if (speaker == CourtroomCharacterIds.Judge) animationController.Attend(CourtroomCharacterIds.Judge, lastHeard);
            else if (speaker == CourtroomCharacterIds.Defence || speaker == CourtroomCharacterIds.Prosecution || speaker == CourtroomCharacterIds.Witness)
            {
                lastHeard = speaker;
                animationController.Attend(CourtroomCharacterIds.Judge, speaker);
            }
        }

        public void BeginAdvocateTurn()
        {
            var player = CourtroomCharacterIds.Player; // counsel for either side (D-429)
            if (player == CourtroomCharacterIds.Judge) { cameraController.SnapFocus(CourtroomCameraTarget.WideCourtroom); dialogue.RefreshCameraLabel(); return; }
            playerMovement?.SetLocked(true);
            if (Closing) animationController.Move(Opponent(player), OwnPlace(Opponent(player)), CourtroomAnimationAction.Listen);
            animationController.MoveIfElsewhere(player, AdvocatePlace(player), CourtroomAnimationAction.Speak);
            ClearTheLine(player);
            animationController.Attend(CourtroomCharacterIds.Judge, player); // the Court listens to the advocate who is speaking
            cameraController.SnapFocus(player == CourtroomCharacterIds.Prosecution ? CourtroomCameraTarget.Prosecution : CourtroomCameraTarget.Defence);
            dialogue.RefreshCameraLabel();
        }

        private static string WitnessOf(CourtroomEvent item) => item.metadata != null && item.metadata.TryGetValue("witness_id", out var id) ? id
            : CourtroomCharacterIds.IsWitness(item.speakerId) ? item.speakerId : CourtroomCharacterIds.Witness;

        public void Dispatch(CourtroomEvent courtroomEvent)
        {
            playerMovement?.SetLocked(true);
            CourtroomRuntimeMonitor.RecordCourtroomEvent(courtroomEvent);
            StageAccused(courtroomEvent);
            if (courtroomEvent.type == CourtroomEventType.WitnessCalled)
                CallWitness(WitnessOf(courtroomEvent));
            else if (courtroomEvent.type == CourtroomEventType.WitnessReturned)
                ReturnWitness(WitnessOf(courtroomEvent));
            else if (courtroomEvent.type == CourtroomEventType.Objection)
                animationController.Move(courtroomEvent.speakerId, OwnPlace(courtroomEvent.speakerId), CourtroomAnimationAction.Gesture); // on their feet where they stand
            else if (courtroomEvent.type == CourtroomEventType.LawyerSpeak || courtroomEvent.type == CourtroomEventType.StudentSpeak)
            {
                if (Closing) animationController.Move(Opponent(courtroomEvent.speakerId), OwnPlace(Opponent(courtroomEvent.speakerId)), CourtroomAnimationAction.Listen); // yields the rostrum
                animationController.Move(courtroomEvent.speakerId, AdvocatePlace(courtroomEvent.speakerId), CourtroomAnimationAction.Speak);
                ClearTheLine(courtroomEvent.speakerId);
            }
            var startsMovement = courtroomEvent.type == CourtroomEventType.WitnessCalled || courtroomEvent.type == CourtroomEventType.WitnessReturned || courtroomEvent.type == CourtroomEventType.Objection || courtroomEvent.type == CourtroomEventType.LawyerSpeak || courtroomEvent.type == CourtroomEventType.StudentSpeak;
            if (!startsMovement) animationController.Play(courtroomEvent.speakerId, courtroomEvent.animation);
            DirectJudgesGaze(courtroomEvent);
            if (courtroomEvent.type != CourtroomEventType.SystemNotice)
                cameraController.Focus(courtroomEvent.camera);
            if (courtroomEvent.type == CourtroomEventType.CourtAdjourned && choreography != null)
                StartCoroutine(choreography.ClearCourt(new Vector3(0f, 0f, -6.7f)));
            dialogue.Present(courtroomEvent);
            Dispatched?.Invoke(courtroomEvent);
        }
    }
}
