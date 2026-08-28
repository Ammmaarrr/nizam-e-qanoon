using System;
using System.Collections.Generic;

namespace NizamEQanoon.Unity
{
    public enum CourtroomEventType
    {
        CourtStart, StudentSpeak, JudgeSpeak, LawyerSpeak, WitnessCalled, WitnessSpeak,
        Objection, JudgeRuling, EvidencePresented, ArgumentStarted, ArgumentEnded, Verdict,
        CourtAdjourned, SystemNotice
    }

    // Asset-facing actions, deliberately independent of model rigs and animation clips.
    public enum CourtroomAnimationAction { Idle, Speak, Listen, Stand, Sit, Gesture, Walk, Gavel, React }
    public enum CourtroomCameraTarget { Judge, Defence, Prosecution, Witness, Accused, WideCourtroom, Evidence }
    public enum CourtroomCharacterRole { Judge, DefenceLawyer, Prosecutor, Witness, Accused }
    public enum CourtroomCharacterState { Seated, Standing, Walking, Speaking, Listening, Waiting }
    public enum CourtroomPositionId { JudgeSeat, DefenceSeat, ProsecutorSeat, WitnessSeat, WitnessStand, AccusedSeat, ClerkSeat, DefenceStanding, ProsecutorStanding, AccusedStanding, CourtEntrance, EvidencePresentation }

    public static class CourtroomCharacterIds
    {
        public const string Judge = "judge_01";
        public const string Defence = "defence_01";
        public const string Prosecution = "prosecutor_01";
        public const string Witness = "witness_01";
        public const string Accused = "accused_01";
        public const string System = "system";

        public static string FromBackendSpeaker(string speaker) => speaker == "judge" ? Judge : speaker == "state_counsel" ? Prosecution : Defence;
        public static string DisplayName(string id) => id == Judge ? "THE COURT" : id == Prosecution ? "STATE COUNSEL" : id == Defence ? "YOU" : id == Witness ? "WITNESS" : id == Accused ? "ACCUSED" : "SYSTEM";
    }

    [Serializable]
    public class CourtroomEvent
    {
        public CourtroomEventType type;
        public string speakerId;
        public string text;
        public CourtroomAnimationAction animation;
        public CourtroomCameraTarget camera;
        public Dictionary<string, string> metadata;

        public CourtroomEvent(CourtroomEventType type, string speakerId, string text, CourtroomCameraTarget camera, CourtroomAnimationAction animation = CourtroomAnimationAction.Speak, Dictionary<string, string> metadata = null)
        {
            this.type = type;
            this.speakerId = speakerId;
            this.text = text;
            this.camera = camera;
            this.animation = animation;
            this.metadata = metadata ?? new Dictionary<string, string>();
        }
    }

    // This adapter is intentionally client-side: the existing service remains the legal authority.
    public static class CourtroomEventAdapter
    {
        public static CourtroomEvent FromReply(AgentReply reply)
        {
            var isJudge = reply.speaker == "judge";
            return new CourtroomEvent(isJudge ? CourtroomEventType.JudgeSpeak : CourtroomEventType.LawyerSpeak,
                CourtroomCharacterIds.FromBackendSpeaker(reply.speaker), reply.text,
                isJudge ? CourtroomCameraTarget.Judge : CourtroomCameraTarget.Prosecution);
        }
    }

    [Serializable] public class BackendConfig { public string baseUrl; public string caseId; public string userSide; public string mode; }
    [Serializable] public class CaseSummary { public string case_id; public string overview; public bool reviewer_approved; }
    [Serializable] public class AgentReply { public string speaker; public string text; public string banner; }
    [Serializable] public class ApiError { public string detail; }
    [Serializable] public class TranscriptTurn { public string speaker; public string text; public TranscriptTurn(string speaker, string text) { this.speaker = speaker; this.text = text; } }
    [Serializable] public class RespondRequest { public string case_id; public string user_side; public string round; public string prompt_version; public TranscriptTurn[] transcript; }
    [Serializable] public class TrialAction { public string type; public string text; public string subtype; public string evidence_id; }
    [Serializable] public class TrialEvent { public string type; public string speaker_id; public string text; }
    [Serializable] public class TrialEvidence { public string id; public string title; public string summary; public bool inspected; public bool presented; }
    [Serializable] public class TrialActionOption { public string type; public string label; public string[] subtypes; }
    [Serializable] public class TrialState { public string session_id; public string stage; public string current_turn; public TrialActionOption[] available_actions; public TrialEvidence[] evidence; public TrialEvent[] events; public TrialEvent feedback; public int score; }
}
