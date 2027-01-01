using UnityEngine;

namespace NizamEQanoon.Unity
{
    // Starts a body clip on the base layer by cross-fading from the current pose (Animator.Play cuts, so poses snapped),
    // and leaves a clip alone that is already playing, so a repeated order does not restart it. A one-shot clip that
    // has finished is played again.
    public static class CourtroomClipBlend
    {
        public const float FadeSeconds = .25f;

        public static void Play(Animator animator, string clip)
        {
            if (animator == null || string.IsNullOrEmpty(clip)) return;
            var hash = Animator.StringToHash(clip);
            if (!animator.isActiveAndEnabled || !animator.HasState(0, hash)) { animator.Play(clip, 0, 0f); return; } // unchanged behaviour where there is nothing to blend
            if (IsPlaying(animator, hash)) return;
            // Clips of people who are only waiting start at a random point, so a row of them does not breathe and shift in step.
            var waiting = clip.EndsWith("_Idle", System.StringComparison.Ordinal) || clip.EndsWith("_Listen", System.StringComparison.Ordinal);
            animator.CrossFadeInFixedTime(hash, FadeSeconds, 0, waiting ? Random.Range(0f, 3f) : 0f);
        }

        public static bool IsPlaying(Animator animator, int hash)
        {
            if (animator.IsInTransition(0)) return animator.GetNextAnimatorStateInfo(0).shortNameHash == hash;
            var current = animator.GetCurrentAnimatorStateInfo(0);
            return current.shortNameHash == hash && (current.loop || current.normalizedTime < 1f);
        }
    }
}
