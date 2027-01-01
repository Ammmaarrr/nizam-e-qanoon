using UnityEngine;

namespace NizamEQanoon.Unity
{
    // Blender clip names stay asset-local; gameplay continues to issue logical actions only.
    public sealed class JudgeAnimationBinding : MonoBehaviour
    {
        private Animator animator;
        public string LastClipName { get; private set; }

        private void Awake() => animator = GetComponent<Animator>();

        private float walkPace = -1f;

        // Plays the entrance walk at the pace the judge is really being moved, so his feet do not slide.
        public void SetWalkPace(float worldSpeed)
        {
            if (animator == null) return;
            if (walkPace < 0f) walkPace = CourtroomWalkPace.Measure(animator, "Walk", name);
            if (walkPace > 0f && worldSpeed > .05f) animator.speed = Mathf.Clamp(worldSpeed / walkPace, .5f, 1.6f);
        }

        public void Play(CourtroomAnimationAction action)
        {
            if (animator != null) animator.speed = 1f;
            LastClipName = action == CourtroomAnimationAction.Speak ? "Judge_Speak"
                : action == CourtroomAnimationAction.Listen ? "Judge_Listen"
                : action == CourtroomAnimationAction.Stand ? "Judge_Stand"
                : action == CourtroomAnimationAction.Sit ? "Judge_Sit"
                : action == CourtroomAnimationAction.Gavel ? "Judge_Gavel"
                : action == CourtroomAnimationAction.Gesture ? "Judge_Gesture"
                : action == CourtroomAnimationAction.Walk ? "Judge_Walk" : "Judge_Idle";
            // The entrance walk exists only on the Tripo re-rig; older rigs stand instead.
            if (action == CourtroomAnimationAction.Walk && animator != null && !animator.HasState(0, Animator.StringToHash(LastClipName))) LastClipName = "Judge_Stand";
            CourtroomClipBlend.Play(animator, LastClipName);
            CourtroomGestureLayer.Play(animator, LastClipName);
        }
    }
}
