using UnityEngine;

namespace NizamEQanoon.Unity
{
    public sealed class CourtroomAnimationBinding : MonoBehaviour
    {
        [SerializeField] private string clipPrefix;
        private Animator animator;
        private bool locomoting;
        public string LastClipName { get; private set; }
        private void Awake() => animator = GetComponent<Animator>();
        public void Configure(string prefix) => clipPrefix = prefix;
        public void Play(CourtroomAnimationAction action)
        {
            locomoting = false;
            if (animator != null) animator.speed = 1f;
            var suffix = action == CourtroomAnimationAction.Speak ? "Speak" : action == CourtroomAnimationAction.Listen ? "Listen" : action == CourtroomAnimationAction.Stand ? "Stand" : action == CourtroomAnimationAction.Sit ? "Sit" : action == CourtroomAnimationAction.Walk ? "Walk" : action == CourtroomAnimationAction.Gesture ? "Gesture" : "Idle";
            LastClipName = clipPrefix + "_" + suffix;
            CourtroomClipBlend.Play(animator, LastClipName);
            CourtroomGestureLayer.Play(animator, LastClipName);
        }

        private float walkClipSpeed = -1f;
        // The walking clip's own forward speed (metres per second of root travel); zero when the clip carries none.
        private float WalkClipSpeed()
        {
            if (walkClipSpeed >= 0f) return walkClipSpeed;
            walkClipSpeed = 0f;
            if (animator == null || animator.runtimeAnimatorController == null) return walkClipSpeed;
            foreach (var clip in animator.runtimeAnimatorController.animationClips)
                if (clip != null && clip.name.IndexOf("Walk", System.StringComparison.OrdinalIgnoreCase) >= 0 && clip.averageSpeed.magnitude > .1f) { walkClipSpeed = clip.averageSpeed.magnitude; break; }
            return walkClipSpeed;
        }

        // Plays the walk at the pace the body actually travels, so the feet do not slide (clamped so a stop or start does not look odd).
        public void SetLocomotion(float normalizedSpeed, float worldSpeed)
        {
            SetLocomotion(normalizedSpeed);
            var clipSpeed = WalkClipSpeed();
            if (animator != null && clipSpeed > 0f && worldSpeed > .05f) animator.speed = Mathf.Clamp(worldSpeed / clipSpeed, .6f, 1.4f);
        }

        public void SetLocomotion(float normalizedSpeed)
        {
            LastClipName = clipPrefix + "_Locomotion";
            if (animator == null) return;
            animator.SetFloat("Speed", Mathf.Clamp01(normalizedSpeed), .08f, Time.deltaTime);
            if (locomoting) return;
            animator.CrossFade(LastClipName, .12f, 0); locomoting = true;
            CourtroomGestureLayer.Play(animator, null); // arms swing with the walk, not a gesture
        }

        public void SetLocomotion(bool walking) => SetLocomotion(walking ? 1f : 0f);
    }
}
