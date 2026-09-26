using System;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.UI;
using TMPro;
using Object = UnityEngine.Object;

namespace NizamEQanoon.Unity.Tests
{
    public class CourtroomPresentationRegressionTests
    {
        [Test]
        public void PakistanFlagUsesHoistStripeAndUpperRightStar()
        {
            var create = typeof(CourtroomBootstrap).GetMethod("CreatePakistanFlagTexture", System.Reflection.BindingFlags.Static | System.Reflection.BindingFlags.NonPublic);
            var texture = (Texture2D)create.Invoke(null, null);
            try
            {
                Assert.AreEqual(1.5f, texture.width / (float)texture.height);
                Assert.AreEqual(Color.white, texture.GetPixel(texture.width / 4 - 1, texture.height / 2));
                var green = texture.GetPixel(texture.width / 4, texture.height / 2);
                Assert.AreEqual(65f / 255f, green.g, .001f);
                var direction = new Vector2(1.125f, 1f).normalized;
                var star = new Vector2(texture.width * .625f, texture.height * .5f) + direction * texture.height * .2f;
                Assert.AreEqual(Color.white, texture.GetPixel((int)star.x, (int)star.y));
                Assert.Greater(star.y, texture.height / 2f, "The star must be above the crescent centre, not below it.");
                Assert.AreEqual(Color.white, texture.GetPixel((int)(texture.width * .625f - texture.height * .26f), texture.height / 2));
            }
            finally { Object.DestroyImmediate(texture); }
        }

        [Test]
        public void RestoredTranscriptIdentifiesItsLastSpeaker()
        {
            var root = new GameObject("Transcript regression");
            var ui = root.AddComponent<CourtroomPresentation>();
            try
            {
                ui.Initialize(new CourtroomSimulation(null));
                ui.RestoreTrialHistory(new[] { new TrialEvent { speaker_id = CourtroomCharacterIds.Witness, text = "Recorded answer" } }, false);
                var label = GameObject.Find("Courtroom UI/Speaker Identity").GetComponent<TMP_Text>().text;
                StringAssert.Contains(CourtroomCharacterIds.DisplayName(CourtroomCharacterIds.Witness), label);
                StringAssert.DoesNotContain("Presiding Judge", label);
                Assert.IsNull(ui.LastEvent, "Restoring history must not replay speech events.");
            }
            finally { DestroyPresentation(root); }
        }

        [Test]
        public void FailedTrialHasRetryAndDoesNotUnlockTextOnRefresh()
        {
            var root = new GameObject("Trial retry regression");
            var ui = root.AddComponent<CourtroomPresentation>();
            try
            {
                ui.Initialize(new CourtroomSimulation(null));
                var retries = 0;
                ui.ConfigureTrial(_ => Assert.Fail("Must not submit text"), () => retries++);
                ui.SetTrialUnavailable("Service unavailable");
                ui.SetOpeningActive(false);
                var submit = GameObject.Find("Courtroom UI/Submit").GetComponent<Button>();
                Assert.IsTrue(submit.interactable);
                Assert.AreEqual("Retry", submit.GetComponentInChildren<TMP_Text>().text);
                Assert.IsFalse(GameObject.Find("Courtroom UI/Student Input").GetComponent<TMP_InputField>().interactable);
                submit.onClick.Invoke();
                Assert.AreEqual(1, retries);
            }
            finally { DestroyPresentation(root); }
        }

        [Test]
        public void CameraCycleLeavesPlayerFollowAndRespectsExplicitQaLock()
        {
            var root = new GameObject("Camera regression");
            var target = new GameObject("Follow target");
            try
            {
                var camera = root.AddComponent<CourtroomCameraController>();
                camera.Focus(CourtroomCameraTarget.Defence);
                camera.BeginPlayerFollow(target.transform);
                camera.CycleView();
                var field = typeof(CourtroomCameraController).GetField("playerFollow", System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.NonPublic);
                Assert.IsNull(field.GetValue(camera));
                camera.HardLock(Vector3.zero, Vector3.forward);
                var label = camera.CurrentViewLabel;
                camera.CycleView();
                Assert.AreEqual(label, camera.CurrentViewLabel);
                camera.ClearHardLock(); camera.CycleView();
                Assert.AreNotEqual(label, camera.CurrentViewLabel);
            }
            finally { Object.DestroyImmediate(root); Object.DestroyImmediate(target); }
        }
        [Test]
        public void RepeatedSpeechAndGestureEventsPreserveCharacterScale()
        {
            var root = new GameObject("Character scale regression");
            try
            {
                root.transform.localScale = Vector3.one * .8f;
                var character = root.AddComponent<CourtroomCharacterController>();
                for (var index = 0; index < 12; index++) character.Play(index % 2 == 0 ? CourtroomAnimationAction.Speak : CourtroomAnimationAction.Gesture);
                Assert.AreEqual(Vector3.one * .8f, root.transform.localScale);
            }
            finally { Object.DestroyImmediate(root); }
        }

        [Test]
        public void CompletionStaysLockedAfterLateEventsAndPromptUpdates()
        {
            var root = new GameObject("Presentation regression");
            var ui = root.AddComponent<CourtroomPresentation>();
            try
            {
                ui.Initialize(new CourtroomSimulation(null));
                ui.ConfigureTrial(_ => { });
                ui.SetTrialStage("closing");
                ui.SetTrialPrompt("Deliver your closing.");
                Assert.IsTrue(GameObject.Find("Courtroom UI/Student Input").GetComponent<TMP_InputField>().interactable);
                ui.ClearTrialDraft();
                ui.SetTrialStage("complete");
                ui.Present(new CourtroomEvent(CourtroomEventType.Verdict, CourtroomCharacterIds.Judge, "Hearing complete.", CourtroomCameraTarget.Judge));
                ui.ShowTrialActions(Array.Empty<TrialChoice>());
                ui.Present(new CourtroomEvent(CourtroomEventType.SystemNotice, CourtroomCharacterIds.System, "Review your feedback.", CourtroomCameraTarget.WideCourtroom));
                ui.SetTrialPrompt("Stale callback must not unlock input.");
                Assert.IsNotNull(GameObject.Find("Courtroom UI/Camera"), "System feedback must not remove camera navigation.");
                Assert.IsFalse(GameObject.Find("Courtroom UI/Student Input").GetComponent<TMP_InputField>().interactable);
                Assert.IsFalse(GameObject.Find("Courtroom UI/Submit").GetComponent<Button>().interactable);
                Assert.IsFalse(GameObject.Find("Courtroom UI/Voice").GetComponent<Button>().interactable);
                Assert.AreEqual("HEARING COMPLETE", GameObject.Find("Courtroom UI/Turn Banner").GetComponent<TMP_Text>().text);
                Assert.Greater(GameObject.Find("Courtroom UI/Case Outcome/Title").GetComponent<RectTransform>().rect.height, 20);
            }
            finally { DestroyPresentation(root); }
        }

        [Test]
        public void RebuiltActionsClearQuestionInputAndAllowTheNextPrompt()
        {
            var root = new GameObject("Presentation regression");
            var ui = root.AddComponent<CourtroomPresentation>();
            try
            {
                ui.Initialize(new CourtroomSimulation(null));
                ui.ConfigureTrial(_ => { });
                ui.SetTrialStage("examination");
                ui.SetTrialPrompt("Ask a question.");
                ui.ClearTrialDraft();
                ui.ShowTrialActions(new[] { new TrialChoice("Ask question", new TrialAction { type = "ASK_QUESTION" }) });
                Assert.IsFalse(GameObject.Find("Courtroom UI/Submit").GetComponent<Button>().interactable);
                ui.SetTrialPrompt("Ask another question.");
                Assert.IsTrue(GameObject.Find("Courtroom UI/Submit").GetComponent<Button>().interactable);
            }
            finally { DestroyPresentation(root); }
        }

        [Test]
        public void EvidenceAndDialogueHaveUsableClippedTextBounds()
        {
            var root = new GameObject("Presentation regression");
            var ui = root.AddComponent<CourtroomPresentation>();
            try
            {
                ui.Initialize(new CourtroomSimulation(null));
                ui.ShowEvidence(new TrialEvidence { title = "Record", summary = "A readable record.", kind = "document" });
                ui.Present(new CourtroomEvent(CourtroomEventType.JudgeSpeak, CourtroomCharacterIds.Judge, "A readable response.", CourtroomCameraTarget.Judge));
                Canvas.ForceUpdateCanvases();
                foreach (var name in new[] { "Courtroom UI/Dialogue Viewport", "Courtroom UI/Evidence Viewer/Content Viewport" })
                {
                    var viewport = GameObject.Find(name);
                    Assert.IsNotNull(viewport.GetComponent<RectMask2D>());
                    var text = viewport.GetComponentInChildren<TMP_Text>();
                    Assert.Greater(text.rectTransform.rect.width, 100);
                    Assert.Greater(text.rectTransform.rect.height, 20);
                    Assert.IsNotEmpty(text.text);
                }
                ui.ShowEvidence(new TrialEvidence { title = "Long record", summary = string.Join("\n", new string[100]).Replace("\n", "A line of evidence.\n"), kind = "document" });
                Canvas.ForceUpdateCanvases();
                var scroll = GameObject.Find("Courtroom UI/Evidence Viewer/Content Viewport").GetComponent<ScrollRect>();
                Assert.IsTrue(scroll.verticalScrollbar.gameObject.activeSelf, "Overflow must expose a scroll control.");
                scroll.verticalScrollbar.value = 1;
                var before = scroll.content.anchoredPosition.y;
                scroll.verticalScrollbar.value = 0;
                Canvas.ForceUpdateCanvases();
                Assert.Greater(scroll.content.anchoredPosition.y, before, "The scrollbar must move the evidence text.");
            }
            finally { DestroyPresentation(root); }
        }

        [Test]
        public void CaseFileShowsBackendScoresAndReturnsToHome()
        {
            var root = new GameObject("Presentation regression");
            var ui = root.AddComponent<CourtroomPresentation>();
            try
            {
                ui.Initialize(new CourtroomSimulation(null));
                ui.ConfigureCaseNavigation(() => { });
                ui.SetTrialStage("complete");
                ui.ShowObjectives(Array.Empty<TrialObjective>(), new[] { new TrialPerformanceMetric { category = "Evidence Handling", score = 7 } }, 7, "finished", "Use the record.");
                GameObject.Find("Courtroom UI/Case File Home/Open Case File").GetComponent<Button>().onClick.Invoke();
                var text = GameObject.Find("Courtroom UI/Case File Panel/Performance Viewport/Performance").GetComponent<TMP_Text>().text;
                StringAssert.Contains("Evidence Handling: 7", text);
                StringAssert.Contains("Use the record.", text);
                GameObject.Find("Courtroom UI/Case File Panel/Close").GetComponent<Button>().onClick.Invoke();
                Assert.IsNotNull(GameObject.Find("Courtroom UI/Case File Home"));
            }
            finally { DestroyPresentation(root); }
        }

        [Test]
        public void SettingsLabelsDoNotOverlapFillsAndSliderChangesVoiceVolume()
        {
            var previousVolume = PlayerPrefs.GetFloat("NizamEQanoon.Audio Voice", 1f);
            var hadPreviousZoom = PlayerPrefs.HasKey("NizamEQanoon.CameraZoom");
            var previousZoom = PlayerPrefs.GetFloat("NizamEQanoon.CameraZoom", .54625f);
            var cameraObject = new GameObject("Camera zoom test", typeof(Camera)); cameraObject.tag = "MainCamera";
            var root = new GameObject("Presentation regression");
            var ui = root.AddComponent<CourtroomPresentation>();
            try
            {
                ui.Initialize(new CourtroomSimulation(null));
                var audio = root.AddComponent<CourtroomAudioManager>();
                audio.Initialize();
                ui.ConfigureAudio(audio);
                GameObject.Find("Courtroom UI/Settings").GetComponent<Button>().onClick.Invoke();
                var slider = GameObject.Find("Courtroom UI/Settings Panel/Voice volume").GetComponent<Slider>();
                var label = slider.transform.Find("Label").GetComponent<RectTransform>();
                Assert.LessOrEqual(label.anchorMax.x, 0f);
                Assert.Less(label.offsetMax.x, 0f);
                slider.value = .25f;
                Assert.AreEqual(.25f, audio.VoiceVolume, .001f);
                Assert.AreEqual(.25f, PlayerPrefs.GetFloat("NizamEQanoon.Audio Voice"), .001f);
                Assert.IsNotNull(slider.handleRect);
                Assert.AreEqual("25%", slider.transform.Find("Value").GetComponent<TMP_Text>().text);
                slider.value = 0;
                Assert.AreEqual(0, audio.VoiceVolume);
                Assert.AreEqual("0%", slider.transform.Find("Value").GetComponent<TMP_Text>().text);
                slider.value = 1;
                Assert.AreEqual(1, audio.VoiceVolume);
                Assert.AreEqual("100%", slider.transform.Find("Value").GetComponent<TMP_Text>().text);
                var zoom = GameObject.Find("Courtroom UI/Settings Panel/Camera zoom").GetComponent<Slider>();
                zoom.value = 0;
                Assert.AreEqual(52f, Camera.main.fieldOfView, .01f);
                zoom.value = 1;
                Assert.AreEqual(28f, Camera.main.fieldOfView, .01f);
                Assert.AreEqual(1, PlayerPrefs.GetFloat("NizamEQanoon.CameraZoom"), .001f);
            }
            finally { PlayerPrefs.SetFloat("NizamEQanoon.Audio Voice", previousVolume); if (hadPreviousZoom) PlayerPrefs.SetFloat("NizamEQanoon.CameraZoom", previousZoom); else PlayerPrefs.DeleteKey("NizamEQanoon.CameraZoom"); PlayerPrefs.Save(); Object.DestroyImmediate(cameraObject); DestroyPresentation(root); }
        }

        private static void DestroyPresentation(GameObject root)
        {
            // Destroy the owned canvas first because runtime OnDestroy uses deferred destruction.
            var canvas = GameObject.Find("Courtroom UI");
            if (canvas != null) Object.DestroyImmediate(canvas);
            Object.DestroyImmediate(root);
        }
    }
}
