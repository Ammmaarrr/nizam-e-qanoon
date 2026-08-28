using System;
using System.Collections;
using System.Linq;
using UnityEngine;

namespace NizamEQanoon.Unity
{
    // The server decides what is legal and available; this component only renders and submits choices.
    public sealed class CourtroomTrialController : MonoBehaviour
    {
        private ITrialBackend backend;
        private CourtroomEventDispatcher dispatcher;
        private CourtroomPresentation presentation;
        private TrialState state;
        private string pendingTextAction;

        public bool CanCaptureText => state != null && !string.IsNullOrWhiteSpace(pendingTextAction);

        public void Initialize(ITrialBackend value, CourtroomEventDispatcher eventDispatcher, CourtroomPresentation ui)
        {
            backend = value; dispatcher = eventDispatcher; presentation = ui;
            presentation.ConfigureTrial(SubmitText);
            StartCoroutine(Create());
        }

        private IEnumerator Create()
        {
            TrialState result = null; string error = null;
            yield return backend.CreateTrial(value => result = value, value => error = value);
            if (result == null) { presentation.SetTrialStatus($"Trial mode unavailable: {error}"); yield break; }
            Apply(result);
        }

        private void SubmitText(string text)
        {
            if (string.IsNullOrWhiteSpace(pendingTextAction)) { presentation.SetTrialStatus("Choose an available action first."); return; }
            StartCoroutine(Act(new TrialAction { type = pendingTextAction, text = text }));
        }

        public void Choose(TrialAction action)
        {
            if (action.type == "ASK_QUESTION" || action.type == "SUBMIT_CLOSING")
            {
                pendingTextAction = action.type;
                presentation.SetTrialPrompt(action.type == "ASK_QUESTION" ? "YOUR TURN — Ask Sana Tariq a question, then Submit or Speak." : "YOUR TURN — Deliver your closing submission, then Submit or Speak.");
                return;
            }
            StartCoroutine(Act(action));
        }

        private IEnumerator Act(TrialAction action)
        {
            if (state == null) yield break;
            TrialState result = null; string error = null;
            presentation.SetTrialStatus("Sending action to the court…");
            yield return backend.SubmitTrialAction(state.session_id, action, value => result = value, value => error = value);
            if (result == null) { presentation.SetTrialStatus($"Action was not accepted: {error}"); yield break; }
            pendingTextAction = null; Apply(result);
        }

        private void Apply(TrialState value)
        {
            state = value;
            foreach (var item in state.events ?? Array.Empty<TrialEvent>()) dispatcher.Dispatch(ToCourtroomEvent(item));
            if (state.feedback != null) presentation.SetTrialStatus($"Score {state.score}: {state.feedback.text}");
            presentation.ShowTrialActions(BuildChoices());
        }

        private TrialChoice[] BuildChoices()
        {
            return (state.available_actions ?? Array.Empty<TrialActionOption>()).SelectMany(option =>
            {
                if (option.type == "OBJECT") return (option.subtypes ?? Array.Empty<string>()).Select(subtype => new TrialChoice($"Object: {subtype}", new TrialAction { type = option.type, subtype = subtype })).ToArray();
                if (option.type == "EXAMINE_EVIDENCE" || option.type == "PRESENT_EVIDENCE") return (state.evidence ?? Array.Empty<TrialEvidence>())
                    .Where(item => option.type == "EXAMINE_EVIDENCE" ? !item.inspected : !item.presented)
                    .Select(item => new TrialChoice($"{option.label}: {item.title}", new TrialAction { type = option.type, evidence_id = item.id })).ToArray();
                return new[] { new TrialChoice(option.label, new TrialAction { type = option.type }) };
            }).ToArray();
        }

        private static CourtroomEvent ToCourtroomEvent(TrialEvent item)
        {
            var type = Enum.TryParse(item.type, out CourtroomEventType parsed) ? parsed : CourtroomEventType.SystemNotice;
            var speaker = string.IsNullOrWhiteSpace(item.speaker_id) ? CourtroomCharacterIds.System : item.speaker_id;
            var camera = speaker == CourtroomCharacterIds.Judge ? CourtroomCameraTarget.Judge : speaker == CourtroomCharacterIds.Witness ? CourtroomCameraTarget.Witness : type == CourtroomEventType.EvidencePresented ? CourtroomCameraTarget.Evidence : CourtroomCameraTarget.WideCourtroom;
            return new CourtroomEvent(type, speaker, item.text, camera, type == CourtroomEventType.JudgeRuling ? CourtroomAnimationAction.Gavel : CourtroomAnimationAction.Speak);
        }
    }

    public sealed class TrialChoice
    {
        public string Label { get; }
        public TrialAction Action { get; }
        public TrialChoice(string label, TrialAction action) { Label = label; Action = action; }
    }
}
