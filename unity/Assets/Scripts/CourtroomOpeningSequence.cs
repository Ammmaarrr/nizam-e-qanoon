using System;
using System.Collections;
using UnityEngine;

namespace NizamEQanoon.Unity
{
    public sealed class CourtroomOpeningSequence : MonoBehaviour
    {
        private CourtroomPresentation presentation;
        private CourtroomEventDispatcher dispatcher;
        private CourtroomCameraController cameraController;
        private CourtroomVoiceController voice;
        private CourtroomChoreographyController choreography;
        private Action completed;
        private bool started;
        public bool HasStarted => started;
        public string Diagnostics { get; private set; } = "Waiting to begin.";

        public void Initialize(CourtroomPresentation ui, CourtroomEventDispatcher eventDispatcher, CourtroomCameraController camera, CourtroomVoiceController voiceController, Action onCompleted, CourtroomChoreographyController choreographyController = null)
        {
            presentation = ui;
            dispatcher = eventDispatcher;
            cameraController = camera;
            voice = voiceController;
            completed = onCompleted;
            choreography = choreographyController;
        }

        public void Begin()
        {
            if (started) return;
            started = true;
            Diagnostics = "Beginning opening sequence.";
            StartCoroutine(Play());
        }

        private IEnumerator Play()
        {
            presentation.SetOpeningActive(true);
            Diagnostics = "Fading into the courtroom.";
            presentation.SetOpeningOverlay(1f, string.Empty);
            yield return Fade(1f, 0f, .6f, string.Empty);
            if (choreography != null) { Diagnostics = "Staging courtroom actors."; yield return choreography.StageCourt(); }

            // Start in the player-facing shot; the old central entrance dolly exposed only the side walls.
            dispatcher.BeginAdvocateTurn();
            yield return Fade(0f, 1f, .3f, string.Empty);
            dispatcher.Dispatch(new CourtroomEvent(CourtroomEventType.JudgeSpeak, CourtroomCharacterIds.Judge, "All rise. This Court is now in session.", CourtroomCameraTarget.Judge, CourtroomAnimationAction.Gavel));
            Diagnostics = "Waiting for opening narration.";
            const string caseTitle = "NIZAM-E-QANOON\nAPPELLATE COURT\nAHMED APPEAL";
            yield return Fade(1f, .38f, .45f, caseTitle);
            yield return new WaitForSeconds(1.8f);
            // A cold local voice model (first synthesis call on a freshly started backend) can take
            // 20-30+ seconds on this hardware - far longer than a silent wait looks intentional. Swap
            // to a visible "preparing" message rather than leaving the case title frozen on screen.
            var waitStarted = Time.realtimeSinceStartup;
            var speechDeadline = waitStarted + 40f;
            var showedPreparingTitle = false;
            while (voice != null && voice.IsNpcSpeaking && Time.realtimeSinceStartup < speechDeadline)
            {
                if (!showedPreparingTitle && Time.realtimeSinceStartup - waitStarted > 1.5f)
                {
                    showedPreparingTitle = true;
                    presentation.SetOpeningOverlay(.38f, "THE JUDGE IS PREPARING TO BEGIN");
                }
                yield return null;
            }
            if (voice != null && voice.IsNpcSpeaking) Debug.LogWarning("Opening voice did not complete in time; continuing the hearing so player controls are not blocked.");
            if (showedPreparingTitle) presentation.SetOpeningOverlay(.38f, caseTitle);
            Diagnostics = "Completing opening sequence.";
            yield return Fade(.38f, 0f, .45f, caseTitle);
            presentation.SetOpeningActive(false);
            dispatcher.BeginAdvocateTurn();
            completed?.Invoke();
            Diagnostics = "Opening completed.";
        }

        private IEnumerator Fade(float from, float to, float seconds, string title)
        {
            var beganAt = Time.realtimeSinceStartup;
            while (Time.realtimeSinceStartup - beganAt < seconds)
            {
                var progress = (Time.realtimeSinceStartup - beganAt) / seconds;
                presentation.SetOpeningOverlay(Mathf.Lerp(from, to, progress), title);
                yield return null;
            }
            presentation.SetOpeningOverlay(to, title);
        }
    }
}
