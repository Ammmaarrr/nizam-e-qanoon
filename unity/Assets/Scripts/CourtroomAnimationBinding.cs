using UnityEngine;

namespace NizamEQanoon.Unity
{
    public sealed class CourtroomAnimationBinding : MonoBehaviour
    {
        [SerializeField] private string clipPrefix;
        private Animator animator;
        public string LastClipName { get; private set; }
        private void Awake() => animator = GetComponent<Animator>();
        public void Configure(string prefix) => clipPrefix = prefix;
        public void Play(CourtroomAnimationAction action)
        {
            var suffix = action == CourtroomAnimationAction.Speak ? "Speak" : action == CourtroomAnimationAction.Listen ? "Listen" : action == CourtroomAnimationAction.Stand ? "Stand" : action == CourtroomAnimationAction.Sit ? "Sit" : action == CourtroomAnimationAction.Walk ? "Walk" : action == CourtroomAnimationAction.Gesture ? "Gesture" : "Idle";
            LastClipName = clipPrefix + "_" + suffix;
            if (animator != null) animator.Play(LastClipName, 0, 0f);
        }
    }
}
