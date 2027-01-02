using UnityEngine;
using UnityEngine.EventSystems;

namespace NizamEQanoon.Unity
{
    // A phone has no keys and no right button (D-439). A tap on the court hurries the speaker, a finger drawn across it looks
    // about, and a finger that began on a button does neither: Unity reports a finger as a mouse click, but not that the click
    // was on a button, so pressing an objection would also have cut off the line it was about.
    public static class CourtroomTouch
    {
        private const float TapTravel = .02f;   // of the screen's height; more than this and the finger is looking, not tapping
        private static int read = -1, finger = -1;
        private static bool onControl, moved, tapped;
        private static Vector2 from, drag;

        public static bool On => Application.isMobilePlatform;
        /// <summary>A press on the court itself, by a click or by a tap.</summary>
        public static bool PressedCourt { get { if (!On) return Input.GetMouseButtonDown(0) && !OverControl(-1); Read(); return tapped; } }
        /// <summary>How far a finger looking about moved this frame, in parts of the screen's height.</summary>
        public static Vector2 Look { get { if (!On) return Vector2.zero; Read(); return drag; } }
        public static bool Looking { get { if (!On) return false; Read(); return finger >= 0 && moved && !onControl; } }
        public static string Hurry => On ? "Tap the court to hurry the speaker." : "Space hurries the speaker.";

        public static bool MouseOverControl => OverControl(-1);
        private static bool OverControl(int pointer) => EventSystem.current != null && EventSystem.current.IsPointerOverGameObject(pointer);

        private static void Read()
        {
            if (read == Time.frameCount) return;
            read = Time.frameCount; tapped = false; drag = Vector2.zero;
            if (Input.touchCount == 0) { finger = -1; return; }
            var touch = Input.GetTouch(0);
            if (touch.phase == TouchPhase.Began) { finger = touch.fingerId; from = touch.position; moved = false; onControl = OverControl(finger); return; }
            if (touch.fingerId != finger) return;
            if ((touch.position - from).magnitude > TapTravel * Screen.height) moved = true;
            if (moved && !onControl) drag = touch.deltaPosition / Screen.height;
            if (touch.phase == TouchPhase.Ended) { tapped = !moved && !onControl; finger = -1; }
            else if (touch.phase == TouchPhase.Canceled) finger = -1;
        }
    }
}
