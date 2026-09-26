using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using UnityEngine;

namespace NizamEQanoon.Unity
{
    public sealed class CourtroomSimulation
    {
        private static readonly string[] Rounds = { "opening", "grounds", "bench", "response_rebuttal", "closing_order" };
        private readonly ICourtroomBackend backend;
        private readonly List<TranscriptTurn> transcript = new List<TranscriptTurn>();
        private int roundIndex;
        private bool loaded;
        private bool busy;
        private bool responseFailed;
        private bool loadFailed;
        private bool lastRequestSucceeded;
        private string pendingPromptVersion;
        private bool scorecardFailed;
        private string scorecardCacheKey;
        public Scorecard Scorecard { get; private set; }
        public bool IsComplete => roundIndex >= Rounds.Length;

        public event Action<CourtroomEvent> EventRaised;
        public event Action StateChanged;
        public bool CanSubmit => loaded && !busy && !responseFailed && roundIndex < Rounds.Length;
        public bool CanRetry => !busy && (scorecardFailed || (loaded && responseFailed && !string.IsNullOrWhiteSpace(pendingPromptVersion)) || (!loaded && loadFailed));
        public string CurrentStage => roundIndex < Rounds.Length ? Rounds[roundIndex] : "adjourned";
        public long LastBackendMilliseconds { get; private set; }

        public CourtroomSimulation(ICourtroomBackend backend) { this.backend = backend; }

        public IEnumerator GetAuthority(string authorityId, Action<AuthorityInfo> success, Action<string> failure) => backend.GetAuthority(authorityId, success, failure);
        public IEnumerator GetPracticeHistory(Action<PracticeHistory> success, Action<string> failure) => backend.GetPracticeHistory(success, failure);

        public IEnumerator LoadCase()
        {
            busy = true;
            loadFailed = false;
            yield return backend.LoadCase(caseInfo =>
            {
                loaded = true;
                Raise(new CourtroomEvent(CourtroomEventType.CourtStart, CourtroomCharacterIds.Judge, "The appeal record is loaded. Begin with the relief you seek and your grounds of appeal.", CourtroomCameraTarget.Judge, CourtroomAnimationAction.Gavel));
                if (!caseInfo.reviewer_approved) Raise(new CourtroomEvent(CourtroomEventType.SystemNotice, CourtroomCharacterIds.System, "Educational prototype: legal packet review is pending.", CourtroomCameraTarget.WideCourtroom, CourtroomAnimationAction.Idle));
            }, message => { loadFailed = true; Error(message); });
            busy = false;
            NotifyStateChanged();
        }

        public IEnumerator Submit(string text)
        {
            if (!CanSubmit || string.IsNullOrWhiteSpace(text)) yield break;
            busy = true;
            responseFailed = false;
            transcript.Add(new TranscriptTurn("student", text.Trim()));
            Raise(new CourtroomEvent(CourtroomEventType.StudentSpeak, CourtroomCharacterIds.Defence, text.Trim(), CourtroomCameraTarget.Defence));
            yield return Request("judge_v1");
            if (!lastRequestSucceeded) { busy = false; NotifyStateChanged(); yield break; }
            yield return AdvanceAfterJudgeReply();
            busy = false;
            NotifyStateChanged();
        }

        public IEnumerator Retry()
        {
            if (!CanRetry) yield break;
            if (loadFailed) { yield return LoadCase(); yield break; }
            busy = true;
            if (scorecardFailed) { yield return RequestScorecard(); busy = false; NotifyStateChanged(); yield break; }
            var promptVersion = pendingPromptVersion;
            yield return Request(promptVersion);
            if (lastRequestSucceeded && promptVersion == "judge_v1") yield return AdvanceAfterJudgeReply();
            busy = false;
            NotifyStateChanged();
        }

        private IEnumerator AdvanceAfterJudgeReply()
        {
            if (roundIndex == Rounds.Length - 1)
            {
                roundIndex++;
                Raise(new CourtroomEvent(CourtroomEventType.CourtAdjourned, CourtroomCharacterIds.Judge, "The Court reserves its order. Your practice feedback will appear in Case File.", CourtroomCameraTarget.Judge, CourtroomAnimationAction.Gavel));
                yield return RequestScorecard();
            }
            else
            {
                roundIndex++;
                // Mirrors the current Flutter client: State counsel opens round four only for an appellant.
                if (roundIndex == 3 && backend.UserSide == "appellant") yield return Request("state_v1");
            }
        }

        private IEnumerator RequestScorecard()
        {
            scorecardFailed = false;
            yield return backend.GetScorecard(new RespondRequest { case_id = backend.CaseId, user_side = backend.UserSide, round = "closing_order", prompt_version = "judge_v1", transcript = transcript.ToArray() },
                value => { Scorecard = value; if (scorecardCacheKey != null) { PlayerPrefs.SetString(scorecardCacheKey, JsonUtility.ToJson(value)); PlayerPrefs.Save(); } }, message => { scorecardFailed = true; Error("Feedback unavailable. Retry to request feedback without repeating your closing. " + message); });
        }

        public IEnumerator ReviewTrial(TrialEvent[] events, string sessionId = null)
        {
            if (busy) yield break;
            scorecardCacheKey = string.IsNullOrEmpty(sessionId) ? null : "NizamEQanoon.Scorecard." + sessionId;
            roundIndex = Rounds.Length;
            if (scorecardCacheKey != null && PlayerPrefs.HasKey(scorecardCacheKey))
            {
                try { Scorecard = JsonUtility.FromJson<Scorecard>(PlayerPrefs.GetString(scorecardCacheKey)); }
                catch (ArgumentException) { PlayerPrefs.DeleteKey(scorecardCacheKey); }
                if (Scorecard?.items != null) { NotifyStateChanged(); yield break; }
            }
            transcript.Clear();
            foreach (var item in events ?? Array.Empty<TrialEvent>())
                if (item.type == "StudentSpeak") transcript.Add(new TranscriptTurn("student", item.text));
            if (transcript.Count == 0) yield break;
            if (transcript.Count > 60) transcript.RemoveRange(0, transcript.Count - 60);
            roundIndex = Rounds.Length; busy = true;
            yield return RequestScorecard();
            busy = false; NotifyStateChanged();
        }

        private IEnumerator Request(string promptVersion)
        {
            AgentReply reply = null;
            string failure = null;
            pendingPromptVersion = promptVersion;
            lastRequestSucceeded = false;
            var stopwatch = Stopwatch.StartNew();
            yield return backend.Respond(new RespondRequest { case_id = backend.CaseId, user_side = backend.UserSide, round = Rounds[roundIndex], prompt_version = promptVersion, transcript = transcript.ToArray() }, value => reply = value, value => failure = value);
            stopwatch.Stop(); LastBackendMilliseconds = stopwatch.ElapsedMilliseconds;
            if (reply == null) { responseFailed = true; Error(failure); yield break; }
            transcript.Add(new TranscriptTurn(reply.speaker, reply.text));
            pendingPromptVersion = null;
            responseFailed = false;
            lastRequestSucceeded = true;
            Raise(CourtroomEventAdapter.FromReply(reply));
            if (!string.IsNullOrWhiteSpace(reply.banner)) Raise(new CourtroomEvent(CourtroomEventType.SystemNotice, CourtroomCharacterIds.System, reply.banner, CourtroomCameraTarget.WideCourtroom, CourtroomAnimationAction.Idle));
        }

        private void Error(string message) => Raise(new CourtroomEvent(CourtroomEventType.SystemNotice, CourtroomCharacterIds.System, $"Backend unavailable: {message}", CourtroomCameraTarget.WideCourtroom, CourtroomAnimationAction.Idle));
        private void Raise(CourtroomEvent courtroomEvent) { UnityEngine.Debug.Log($"Courtroom event: {courtroomEvent.type} ({courtroomEvent.speakerId})"); EventRaised?.Invoke(courtroomEvent); }
        private void NotifyStateChanged() => StateChanged?.Invoke();
    }
}
