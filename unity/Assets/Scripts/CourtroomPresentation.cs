using System.Collections.Generic;
using System;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;

namespace NizamEQanoon.Unity
{
    public sealed class CourtroomPresentation : MonoBehaviour
    {
        private readonly List<string> history = new List<string>();
        private Text dialogue;
        private Text status;
        private InputField input;
        private Button submit;
        private Button voice;
        private Text voiceLabel;
        private Text submitLabel;
        private Text turnBanner;
        private Transform uiRoot;
        private Transform trialActions;
        private CourtroomSimulation simulation;
        private CourtroomVoiceController voiceController;
        private Action<string> trialSubmission;
        public CourtroomEvent LastEvent { get; private set; }

        public void Initialize(CourtroomSimulation value)
        {
            simulation = value;
            BuildUi(); simulation.StateChanged += UpdateActionButton; UpdateActionButton();
        }

        private void OnDestroy()
        {
            if (simulation == null) return;
            simulation.StateChanged -= UpdateActionButton;
            if (voiceController != null) voiceController.VoiceStateChanged -= UpdateActionButton;
        }

        private void BuildUi()
        {
            if (FindFirstObjectByType<EventSystem>() == null) new GameObject("EventSystem", typeof(EventSystem), typeof(StandaloneInputModule));
            var canvas = new GameObject("Courtroom UI", typeof(Canvas), typeof(CanvasScaler), typeof(GraphicRaycaster)).GetComponent<Canvas>();
            uiRoot = canvas.transform;
            canvas.renderMode = RenderMode.ScreenSpaceOverlay;
            canvas.GetComponent<CanvasScaler>().uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
            canvas.GetComponent<CanvasScaler>().referenceResolution = new Vector2(1280, 720);
            var font = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
            turnBanner = CreateTextAt(canvas.transform, "Turn Banner", new Vector2(0, 1), new Vector2(1, 1), new Vector2(24, -92), new Vector2(-300, -20), TextAnchor.MiddleLeft, font, 21); turnBanner.color = new Color(.35f, .95f, 1f);
            dialogue = CreateTextAt(canvas.transform, "Dialogue", Vector2.zero, Vector2.one, new Vector2(24, 175), new Vector2(-300, -105), TextAnchor.UpperLeft, font, 18);
            status = CreateTextAt(canvas.transform, "Status", new Vector2(0, 0), new Vector2(1, 0), new Vector2(24, 110), new Vector2(-300, 158), TextAnchor.MiddleLeft, font, 15);
            input = CreateInput(canvas.transform, font);
            submit = CreateButton(canvas.transform, font);
            voice = CreateVoiceButton(canvas.transform, font);
            submit.onClick.AddListener(() =>
            {
                if (trialSubmission != null) { var trialText = input.text; input.text = ""; trialSubmission(trialText); return; }
                if (simulation.CanRetry) StartCoroutine(simulation.Retry());
                else if (simulation.CanSubmit) { var text = input.text; input.text = ""; StartCoroutine(simulation.Submit(text)); }
            });
        }

        public void ConfigureVoice(CourtroomVoiceController controller) { voiceController = controller; voice.onClick.AddListener(controller.ToggleRecording); controller.VoiceStateChanged += UpdateActionButton; UpdateActionButton(); }
        public void ConfigureAudio(CourtroomAudioManager audio)
        {
            CreateVolumeSlider("Voice volume", -24, audio.VoiceVolume, value => audio.VoiceVolume = value);
            CreateVolumeSlider("Music volume", -52, audio.MusicVolume, value => audio.MusicVolume = value);
            CreateVolumeSlider("SFX volume", -80, audio.SfxVolume, value => audio.SfxVolume = value);
            CreateVolumeSlider("Ambient volume", -108, audio.AmbientVolume, value => audio.AmbientVolume = value);
        }
        public void SetPlayerTranscript(string text) { input.text = text; status.text = "Transcript ready. Review it, then submit."; }
        public void SetVoiceStatus(string text) { status.text = text; }
        public void ConfigureTrial(Action<string> submitTrial) { trialSubmission = submitTrial; }
        public void SetTrialStatus(string text) { status.text = text; }
        public void SetTrialPrompt(string text) { turnBanner.text = text; input.interactable = true; submit.interactable = true; submitLabel.text = "Submit"; }
        public void ShowTrialActions(IEnumerable<TrialChoice> choices)
        {
            if (trialActions == null)
            {
                trialActions = new GameObject("Trial Actions", typeof(RectTransform)).transform;
                var panel = (RectTransform)trialActions; panel.anchorMin = Vector2.zero; panel.anchorMax = Vector2.one; panel.offsetMin = panel.offsetMax = Vector2.zero;
            }
            trialActions.SetParent(uiRoot, false);
            foreach (Transform child in trialActions) Destroy(child.gameObject);
            var y = -130f;
            foreach (var choice in choices)
            {
                var button = CreateTrialButton(trialActions, choice, y); y -= 42f;
            }
            if (trialSubmission != null && input.interactable) turnBanner.text = "YOUR TURN — Select a court action. For a question or closing, type below or use Speak.";
        }

        public void Present(CourtroomEvent courtroomEvent)
        {
            LastEvent = courtroomEvent;
            history.Add($"<b>{CourtroomCharacterIds.DisplayName(courtroomEvent.speakerId)}</b>\n{courtroomEvent.text}");
            if (history.Count > 3) history.RemoveAt(0);
            dialogue.text = string.Join("\n\n", history);
            status.text = courtroomEvent.type == CourtroomEventType.SystemNotice ? courtroomEvent.text : "Listen to the court. Your turn will be highlighted when you can respond.";
            UpdateActionButton();
        }

        private void UpdateActionButton()
        {
            submitLabel.text = simulation.CanRetry ? "Retry" : "Submit";
            var playerTurn = voiceController == null ? simulation.CanSubmit : voiceController.IsPlayerTurn;
            input.interactable = playerTurn;
            submit.interactable = playerTurn || simulation.CanRetry;
            if (voiceController != null) { voice.interactable = voiceController.IsRecording || (voiceController.IsPlayerTurn && voiceController.IsSpeechRecognitionConfigured); voiceLabel.text = voiceController.IsRecording ? "Stop & transcribe" : "Speak"; }
            if (simulation.CanRetry) turnBanner.text = "REQUEST FAILED — Retry when ready.";
            else if (playerTurn) turnBanner.text = $"YOUR TURN — {PlayerPrompt()}\nType below, or press Speak and then Stop & transcribe.";
            else turnBanner.text = "COURT IS SPEAKING — Listen. Your response controls unlock when the court finishes.";
        }

        private static Text CreateText(Transform parent, string name, Vector2 min, Vector2 max, TextAnchor alignment, Font font, int size)
        {
            var result = new GameObject(name, typeof(Text)).GetComponent<Text>(); result.transform.SetParent(parent, false); result.font = font; result.fontSize = size; result.color = Color.white; result.alignment = alignment; result.horizontalOverflow = HorizontalWrapMode.Wrap; result.verticalOverflow = VerticalWrapMode.Overflow;
            var rect = result.rectTransform; rect.anchorMin = new Vector2(0, 0); rect.anchorMax = new Vector2(1, 1); rect.offsetMin = min; rect.offsetMax = max; return result;
        }
        private static Text CreateTextAt(Transform parent, string name, Vector2 anchorMin, Vector2 anchorMax, Vector2 offsetMin, Vector2 offsetMax, TextAnchor alignment, Font font, int size)
        {
            var result = new GameObject(name, typeof(Text)).GetComponent<Text>(); result.transform.SetParent(parent, false); result.font = font; result.fontSize = size; result.color = Color.white; result.alignment = alignment; result.horizontalOverflow = HorizontalWrapMode.Wrap; result.verticalOverflow = VerticalWrapMode.Overflow;
            var rect = result.rectTransform; rect.anchorMin = anchorMin; rect.anchorMax = anchorMax; rect.offsetMin = offsetMin; rect.offsetMax = offsetMax; return result;
        }
        private static InputField CreateInput(Transform parent, Font font)
        {
            var root = new GameObject("Student Input", typeof(Image), typeof(InputField)); root.transform.SetParent(parent, false); var rect = root.GetComponent<RectTransform>(); rect.anchorMin = new Vector2(0, 0); rect.anchorMax = new Vector2(1, 0); rect.offsetMin = new Vector2(24, 24); rect.offsetMax = new Vector2(-190, 86); root.GetComponent<Image>().color = new Color(.95f, .95f, .9f, .95f);
            var text = CreateText(root.transform, "Text", new Vector2(12, 4), new Vector2(-12, -4), TextAnchor.MiddleLeft, font, 17); text.color = Color.black;
            var placeholder = CreateText(root.transform, "Placeholder", new Vector2(12, 4), new Vector2(-12, -4), TextAnchor.MiddleLeft, font, 17); placeholder.text = "Type your response, or use Speak when YOUR TURN appears."; placeholder.color = new Color(.3f, .3f, .3f, .8f);
            var input = root.GetComponent<InputField>(); input.targetGraphic = root.GetComponent<Image>(); input.textComponent = text; input.placeholder = placeholder; input.lineType = InputField.LineType.MultiLineNewline; return input;
        }
        private Button CreateButton(Transform parent, Font font)
        {
            var root = new GameObject("Submit", typeof(Image), typeof(Button)); root.transform.SetParent(parent, false); var rect = root.GetComponent<RectTransform>(); rect.anchorMin = new Vector2(1, 0); rect.anchorMax = new Vector2(1, 0); rect.offsetMin = new Vector2(-178, 24); rect.offsetMax = new Vector2(-24, 86); root.GetComponent<Image>().color = new Color(.76f, .58f, .18f);
            submitLabel = CreateText(root.transform, "Label", Vector2.zero, Vector2.zero, TextAnchor.MiddleCenter, font, 17); submitLabel.text = "Submit"; var button = root.GetComponent<Button>(); button.targetGraphic = root.GetComponent<Image>(); return button;
        }
        private Button CreateVoiceButton(Transform parent, Font font)
        {
            var root = new GameObject("Voice", typeof(Image), typeof(Button)); root.transform.SetParent(parent, false); var rect = root.GetComponent<RectTransform>(); rect.anchorMin = rect.anchorMax = new Vector2(1, 0); rect.offsetMin = new Vector2(-178, 94); rect.offsetMax = new Vector2(-24, 142); root.GetComponent<Image>().color = new Color(.18f, .42f, .52f); voiceLabel = CreateText(root.transform, "Label", Vector2.zero, Vector2.zero, TextAnchor.MiddleCenter, font, 15); voiceLabel.text = "Speak"; var button = root.GetComponent<Button>(); button.targetGraphic = root.GetComponent<Image>(); return button;
        }
        private Button CreateTrialButton(Transform parent, TrialChoice choice, float y)
        {
            var root = new GameObject(choice.Label, typeof(Image), typeof(Button)); root.transform.SetParent(parent, false);
            var rect = root.GetComponent<RectTransform>(); rect.anchorMin = rect.anchorMax = new Vector2(1, 1); rect.sizeDelta = new Vector2(240, 34); rect.anchoredPosition = new Vector2(-144, y);
            root.GetComponent<Image>().color = new Color(.18f, .42f, .52f, .95f);
            var label = CreateText(root.transform, "Label", Vector2.zero, Vector2.zero, TextAnchor.MiddleCenter, Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf"), 12); label.text = choice.Label;
            var button = root.GetComponent<Button>(); button.targetGraphic = root.GetComponent<Image>(); button.onClick.AddListener(() => SendTrialChoice(choice)); return button;
        }
        private void SendTrialChoice(TrialChoice choice)
        {
            var controller = FindFirstObjectByType<CourtroomTrialController>();
            if (controller == null) { SetTrialStatus("Trial controls are not ready."); return; }
            controller.Choose(choice.Action);
        }
        private void CreateVolumeSlider(string name, float y, float value, UnityEngine.Events.UnityAction<float> changed)
        {
            var root = new GameObject(name, typeof(Slider)); root.transform.SetParent(uiRoot, false); var rect = root.GetComponent<RectTransform>(); rect.anchorMin = rect.anchorMax = new Vector2(1, 1); rect.sizeDelta = new Vector2(150, 18); rect.anchoredPosition = new Vector2(-99, y);
            var slider = root.GetComponent<Slider>(); slider.minValue = 0; slider.maxValue = 1; slider.value = value; slider.onValueChanged.AddListener(changed);
            var label = CreateText(root.transform, "Label", new Vector2(-110, 0), new Vector2(-4, 0), TextAnchor.MiddleRight, Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf"), 11); label.text = name.Replace(" volume", "");
            var background = new GameObject("Background", typeof(Image)).GetComponent<Image>(); background.transform.SetParent(root.transform, false); background.rectTransform.anchorMin = Vector2.zero; background.rectTransform.anchorMax = Vector2.one; background.color = new Color(.1f, .1f, .1f, .8f);
            var fill = new GameObject("Fill", typeof(Image)).GetComponent<Image>(); fill.transform.SetParent(background.transform, false); fill.rectTransform.anchorMin = Vector2.zero; fill.rectTransform.anchorMax = new Vector2(value, 1); fill.color = new Color(.18f, .42f, .52f); slider.fillRect = fill.rectTransform;
        }
        private string PlayerPrompt()
        {
            return trialSubmission != null ? "Select a court action. Questions and a closing can be typed or spoken after you select them." : simulation.CurrentStage == "opening" ? "Make your opening submission: name the appeal ground and supporting record fact." : "Respond to the court's latest question using the dialogue above.";
        }
    }
}
