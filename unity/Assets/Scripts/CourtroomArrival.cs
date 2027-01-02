using System.Diagnostics;
using System.Text;
using TMPro;
using UnityEngine;
using UnityEngine.UI;

namespace NizamEQanoon.Unity
{
    // The room is built in one frame, which on a phone is seconds of a blank screen (D-439). This card is up before that frame
    // begins and gone when the menu is there. It also says in the log how long each part of the building took.
    public sealed class CourtroomArrival
    {
        private readonly GameObject card;
        private readonly Stopwatch clock = Stopwatch.StartNew();
        private readonly StringBuilder parts = new StringBuilder();
        private long before;

        public CourtroomArrival(bool shown)
        {
            if (!shown) return;
            card = new GameObject("Courtroom Arrival", typeof(Canvas), typeof(CanvasScaler));
            var canvas = card.GetComponent<Canvas>(); canvas.renderMode = RenderMode.ScreenSpaceOverlay; canvas.sortingOrder = 500;
            var scaler = card.GetComponent<CanvasScaler>(); scaler.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize; scaler.referenceResolution = new Vector2(1280f, 720f); scaler.matchWidthOrHeight = 1f;
            var ground = new GameObject("Ground", typeof(Image)); ground.transform.SetParent(card.transform, false); ground.GetComponent<Image>().color = new Color(.043f, .094f, .082f);
            Fill((RectTransform)ground.transform, Vector2.zero);
            Line("NOMOSPHERE", CourtroomStyle.Serif, 46f, new Color(.83f, .65f, .34f), 24f);
            Line("The court is being made ready", CourtroomStyle.Sans, 20f, new Color(.80f, .84f, .81f), -34f);
        }

        private void Line(string words, TMP_FontAsset font, float size, Color colour, float height)
        {
            var line = new GameObject(words, typeof(TextMeshProUGUI)); line.transform.SetParent(card.transform, false);
            var text = line.GetComponent<TextMeshProUGUI>(); if (font != null) text.font = font;
            text.text = words; text.fontSize = size; text.color = colour; text.alignment = TextAlignmentOptions.Center; text.raycastTarget = false;
            Fill((RectTransform)line.transform, new Vector2(0f, height));
        }

        private static void Fill(RectTransform rect, Vector2 at) { rect.anchorMin = Vector2.zero; rect.anchorMax = Vector2.one; rect.sizeDelta = Vector2.zero; rect.anchoredPosition = at; }

        public void Built(string part) { parts.Append(' ').Append(part).Append(' ').Append(clock.ElapsedMilliseconds - before).Append(" ms,"); before = clock.ElapsedMilliseconds; }

        public void Done()
        {
            UnityEngine.Debug.Log($"Courtroom built in {clock.ElapsedMilliseconds} ms:{parts.ToString().TrimEnd(',')}.");
            if (card != null) Object.Destroy(card, .1f);
        }
    }
}
