using System;
using TMPro;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;

namespace NizamEQanoon.Unity
{
    // Speaking to the court (D-431): the microphone beside the objections, the words appearing as they are said, and a draft in
    // Urdu that reads as Urdu.
    public sealed partial class CourtroomPresentation
    {
        private string voiceStatus = string.Empty, dictationBase = string.Empty, lastDictated;
        private int dictationRevision; private bool dictating; private float speakPressedAt;

        // ---- the draft --------------------------------------------------------------------------------------------------
        // An input field draws its letters unjoined and left to right, so Urdu in it is unreadable. What is typed or dictated
        // is kept as it is; a label over the field shows it joined and right to left (D-408's shaping).
        private TMP_Text draftReading;
        private void CreateDraftReading(Transform field, TMP_FontAsset font)
        {
            draftReading = CreateText(field, "Urdu Reading", new Vector2(12, 4), new Vector2(-12, -4), TextAnchor.MiddleRight, font, 17);
            draftReading.color = Color.black; draftReading.raycastTarget = false; draftReading.richText = true; draftReading.gameObject.SetActive(false);
        }
        private void ShowDraft()
        {
            if (draftReading == null || input == null) return;
            var urdu = UrduText.HasUrdu(input.text);
            draftReading.gameObject.SetActive(urdu);
            input.textComponent.alpha = urdu ? 0f : 1f; input.customCaretColor = urdu; if (urdu) input.caretColor = new Color(0f, 0f, 0f, 0f);
            if (urdu) draftReading.text = UrduTextTmp.ForTarget(draftReading, input.text.Replace("<", "‹")); // a typed "<" is not a tag
        }
        private float DraftHeight => draftReading != null && draftReading.gameObject.activeSelf ? draftReading.preferredHeight : input.textComponent.preferredHeight;
        public string Draft => input.text;

        /// <summary>The player has begun to speak. What they typed stays before the words; a dictation they left untouched is said again.</summary>
        public void BeginDictation()
        {
            dictating = true; dictationRevision = DraftRevision;
            dictationBase = lastDictated != null && input.text == lastDictated && trialStage != "closing" ? string.Empty : input.text.TrimEnd();
        }
        private string Dictated(string words) => dictationBase.Length == 0 ? words : dictationBase + " " + words;
        private bool DraftOpen => input.gameObject.activeInHierarchy && input.interactable;

        /// <summary>The words so far, while they are still being said.</summary>
        public void PreviewDictation(string words)
        {
            if (!dictating || string.IsNullOrWhiteSpace(words) || DraftRevision != dictationRevision) return;
            if (DraftOpen) { input.SetTextWithoutNotify(Dictated(words)); ShowDraft(); }
            else { voiceStatus = "“" + words + "”"; status.text = UrduTextTmp.ForTarget(status, voiceStatus); }
        }
        /// <summary>The words as finally read, or null when they were acted on or there were none.</summary>
        public void EndDictation(string words)
        {
            if (!dictating && words == null) return;
            var untouched = DraftRevision == dictationRevision; dictating = false;
            if (words == null) { if (untouched) { input.SetTextWithoutNotify(dictationBase); ShowDraft(); } return; }
            input.text = lastDictated = Dictated(words);
            SetVoiceStatus(liveLayout ? CourtroomTouch.On ? $"Press {submitLabel.text} to say it to the court, or correct it first." : "Press Enter to say it to the court, or correct it first." : "Transcript ready. Review it, then submit.");
            FocusDraft(); if (input.isFocused || DraftOpen) input.MoveTextEnd(false);
        }
        public void SendDraft() { if (submit != null && submit.interactable && submit.gameObject.activeInHierarchy && !string.IsNullOrWhiteSpace(input.text)) submit.onClick.Invoke(); }

        // ---- the microphone's place in the bar ------------------------------------------------------------------------------
        private Button microphone; private TMP_Text microphoneLabel; private Image microphoneLevel, microphoneTone;
        private void BuildMicrophone()
        {
            if (microphone != null) Destroy(microphone.gameObject);
            var index = chips.Count; var width = (LiveSideWidth - 16f - ChipGap) / 2f; if (index % 2 == 0) width = LiveSideWidth - 16f; // a row of its own for the Judge
            microphone = PlainButton(objectionBar, "Speak", string.Empty, CourtroomStyle.PineLift); microphoneTone = microphone.GetComponent<Image>();
            var rect = (RectTransform)microphone.transform; rect.anchorMin = rect.anchorMax = rect.pivot = new Vector2(0, 1); rect.sizeDelta = new Vector2(width, ChipHeight);
            rect.anchoredPosition = new Vector2(8f + index % 2 * (width + ChipGap), -26f - index / 2 * (ChipHeight + ChipGap));
            microphoneLevel = new GameObject("Level", typeof(Image)).GetComponent<Image>(); microphoneLevel.transform.SetParent(microphone.transform, false); microphoneLevel.transform.SetAsFirstSibling();
            microphoneLevel.color = new Color(.83f, .65f, .34f, .42f); microphoneLevel.raycastTarget = false;
            microphoneLevel.rectTransform.anchorMin = Vector2.zero; microphoneLevel.rectTransform.anchorMax = new Vector2(0, 1); microphoneLevel.rectTransform.offsetMin = new Vector2(3, 3); microphoneLevel.rectTransform.offsetMax = new Vector2(0, -3);
            microphoneLabel = microphone.transform.Find("Label").GetComponent<TMP_Text>(); microphoneLabel.alignment = Map(TextAnchor.MiddleLeft); microphoneLabel.lineSpacing = -22; microphoneLabel.fontSize = 12.5f;
            microphoneLabel.textWrappingMode = TextWrappingModes.NoWrap; microphoneLabel.overflowMode = TextOverflowModes.Ellipsis;
            microphoneLabel.rectTransform.offsetMin = new Vector2(34, 1); microphoneLabel.rectTransform.offsetMax = new Vector2(-4, -1);
            var cap = CreateTextAt(microphone.transform, "Key", Vector2.zero, new Vector2(0, 1), new Vector2(6, 6), new Vector2(29, -6), TextAnchor.MiddleCenter, DefaultFont(), 10); cap.text = CourtroomTouch.On ? string.Empty : "F8"; cap.color = CourtroomStyle.Brass; cap.raycastTarget = false;
            if (CourtroomTouch.On) microphoneLabel.rectTransform.offsetMin = new Vector2(12, 1);
            microphone.onClick.AddListener(() => voiceController?.ToggleRecording());
            RefreshMicrophone(false);
        }
        private void RefreshMicrophone(bool complete)
        {
            if (microphone == null || voiceController == null) return;
            microphone.interactable = !complete && voiceController.IsSpeechRecognitionConfigured;
            microphoneLabel.text = voiceController.IsRecording ? voiceController.IsHeld ? "Let go when done" : "Listening… press to stop" : voiceController.IsReading ? "Reading…" : Two("Speak");
            microphoneTone.color = voiceController.IsRecording ? CourtroomStyle.BrassDeep : CourtroomStyle.PineLift;
        }
        private void MicrophoneLevel()
        {
            if (microphoneLevel == null) return;
            var level = voiceController != null && voiceController.IsHearing ? voiceController.Level : 0f; var width = ((RectTransform)microphone.transform).rect.width - 6f;
            microphoneLevel.rectTransform.offsetMax = new Vector2(3f + width * level, -3f); microphoneLevel.rectTransform.anchorMax = new Vector2(0, 1);
        }

        // ---- settings -------------------------------------------------------------------------------------------------------
        private void CreateSpeechCyclers(Transform parent, float courtY, float languageY, float sendY)
        {
            if (trialMode) CreateCycler(parent, "Court Language", "The court speaks", courtY, new[] { "BOTH", "URDU", "ENGLISH" }, () => CourtLanguage.Index, next => CourtLanguage.Index = next);
            var codes = new[] { "auto", "en", "ur" };
            CreateCycler(parent, "Speech Language", "I speak", languageY, new[] { "EITHER", "ENGLISH", "URDU" }, () => Mathf.Max(0, Array.IndexOf(codes, PlayerPrefs.GetString(CourtroomVoiceController.LanguageKey, "auto"))),
                next => PlayerPrefs.SetString(CourtroomVoiceController.LanguageKey, codes[next]));
            CreateCycler(parent, "After Speaking", "After I speak", sendY, new[] { "LET ME CHECK", "SEND" }, () => PlayerPrefs.GetInt(CourtroomVoiceController.SendKey, 0), next => PlayerPrefs.SetInt(CourtroomVoiceController.SendKey, next));
        }
        private Action settingsRefresh; // a choice offered in two places reads the same in both
        private void CreateCycler(Transform parent, string name, string caption, float y, string[] options, Func<int> read, Action<int> write)
        {
            var root = new GameObject(name, typeof(Image), typeof(Button)); root.transform.SetParent(parent, false);
            var rect = (RectTransform)root.transform; rect.anchorMin = rect.anchorMax = Vector2.one; rect.sizeDelta = new Vector2(156, 22); rect.anchoredPosition = new Vector2(-132, y);
            var image = root.GetComponent<Image>(); image.color = new Color(.07f, .12f, .10f, .8f); ApplyButtonChrome(image);
            var label = CreateTextAt(root.transform, "Label", Vector2.zero, new Vector2(0, 1), new Vector2(-170, 0), new Vector2(-8, 0), TextAnchor.MiddleRight, DefaultFont(), 12); label.text = caption; label.raycastTarget = false;
            var value = CreateTextAt(root.transform, "Value", Vector2.zero, Vector2.one, new Vector2(8, 0), new Vector2(-8, 0), TextAnchor.MiddleCenter, DefaultFont(), 11); value.raycastTarget = false; value.richText = true;
            value.text = Segments(options, read()); settingsRefresh += () => { if (value != null) value.text = Segments(options, read()); };
            var button = root.GetComponent<Button>(); button.targetGraphic = image; AddHoverPulse(button);
            button.onClick.AddListener(() => { write((read() + 1) % options.Length); PlayerPrefs.Save(); value.text = Segments(options, read()); settingsRefresh?.Invoke(); });
        }
    }
}
