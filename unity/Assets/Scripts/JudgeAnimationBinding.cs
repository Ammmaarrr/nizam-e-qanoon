using UnityEngine;

namespace NizamEQanoon.Unity
{
    // Blender clip names stay asset-local; gameplay continues to issue logical actions only.
    public sealed class JudgeAnimationBinding : MonoBehaviour
    {
        private Animator animator;
        public string LastClipName { get; private set; }

        private void Awake() => animator = GetComponent<Animator>();

        public void Play(CourtroomAnimationAction action)
        {
            LastClipName = action == CourtroomAnimationAction.Speak ? "Judge_Speak"
                : action == CourtroomAnimationAction.Listen ? "Judge_Listen"
                : action == CourtroomAnimationAction.Stand ? "Judge_Stand"
                : action == CourtroomAnimationAction.Sit ? "Judge_Sit"
                : action == CourtroomAnimationAction.Gavel ? "Judge_Gavel"
                : action == CourtroomAnimationAction.Gesture ? "Judge_Gesture" : "Judge_Idle";
            if (animator != null) animator.Play(LastClipName, 0, 0f);
            CourtroomGestureLayer.Play(animator, LastClipName);
        }
    }
}
