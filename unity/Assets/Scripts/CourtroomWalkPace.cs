using UnityEngine;

namespace NizamEQanoon.Unity
{
    // How fast a walking clip carries its feet, so the body can be moved at the same pace (no sliding). Clips that carry root
    // motion report it as averageSpeed; in-place clips report nothing, so the pace is then measured from the stride: the
    // stance foot moves backwards against the body at exactly the speed the body should be travelling.
    public static class CourtroomWalkPace
    {
        private const int Samples = 32;

        // Metres per second, or 0 when it cannot be measured. Logged once per call so the value can be checked on a device.
        public static float Measure(Animator animator, string clipNameContains, string who)
        {
            if (animator == null || animator.runtimeAnimatorController == null || !animator.isHuman) return 0f;
            AnimationClip walk = null;
            foreach (var clip in animator.runtimeAnimatorController.animationClips)
                if (clip != null && clip.name.IndexOf(clipNameContains, System.StringComparison.OrdinalIgnoreCase) >= 0) { walk = clip; break; }
            if (walk == null) { Debug.Log($"Walk pace {who}: no clip named *{clipNameContains}*"); return 0f; }
            var fromClip = walk.averageSpeed.magnitude;
            var pace = fromClip > .1f ? fromClip : Stride(animator, walk);
            Debug.Log($"Walk pace {who}: clip {walk.name}, root speed {fromClip:0.00} m/s, stride pace {pace:0.00} m/s, clip length {walk.length:0.00} s");
            return pace;
        }

        private static float Stride(Animator animator, AnimationClip clip)
        {
            var foot = animator.GetBoneTransform(HumanBodyBones.LeftFoot);
            var left = animator.GetBoneTransform(HumanBodyBones.LeftUpperLeg);
            var right = animator.GetBoneTransform(HumanBodyBones.RightUpperLeg);
            if (foot == null || left == null || right == null || clip.length < .2f) return 0f;
            var rootTransform = animator.transform;
            var savedPosition = rootTransform.position; var savedRotation = rootTransform.rotation;
            var along = new float[Samples];
            for (var i = 0; i < Samples; i++)
            {
                clip.SampleAnimation(animator.gameObject, clip.length * i / Samples);
                var forward = CourtroomHeadLook.BodyForward(left.position, right.position);
                along[i] = Vector3.Dot(foot.position - rootTransform.position, forward);
            }
            rootTransform.SetPositionAndRotation(savedPosition, savedRotation);
            var dt = clip.length / Samples; var sum = 0f; var count = 0; var fastest = 0f;
            var back = new float[Samples];
            for (var i = 0; i < Samples; i++) { back[i] = -(along[(i + 1) % Samples] - along[i]) / dt; fastest = Mathf.Max(fastest, back[i]); }
            for (var i = 0; i < Samples; i++) if (back[i] > fastest * .6f) { sum += back[i]; count++; } // the stance phase
            return count == 0 ? 0f : sum / count;
        }
    }
}
