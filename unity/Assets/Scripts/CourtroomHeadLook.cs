using UnityEngine;

namespace NizamEQanoon.Unity
{
    // Turns a humanoid's head (and a little of the neck) towards a person of interest after the body clip has played, so a
    // judge who speaks or listens is seen looking at the advocate or witness. Small, slow movements only: the turn is
    // limited to about 35 degrees sideways and a few degrees up or down, and fades in and out over about 0.6 s.
    public sealed class CourtroomHeadLook : MonoBehaviour
    {
        public const float MaxYaw = 35f, MaxPitchUp = 8f, MaxPitchDown = 18f, FadeSeconds = .6f, HeadShare = .65f;
        private Animator animator;
        private Transform head, neck;
        private float weight;
        private Vector3 smoothedAim;
        public Transform Target { get; set; }

        private void Awake() => animator = GetComponent<Animator>();

        private void LateUpdate()
        {
            if (animator == null || !animator.isHuman) return;
            if (head == null) { head = animator.GetBoneTransform(HumanBodyBones.Head); neck = animator.GetBoneTransform(HumanBodyBones.Neck); }
            if (head == null) return;
            weight = Mathf.MoveTowards(weight, Target != null ? 1f : 0f, Time.deltaTime / FadeSeconds);
            if (Target != null)
            {
                var aim = AimPoint(Target);
                smoothedAim = weight <= .001f ? aim : Vector3.Lerp(smoothedAim, aim, 1f - Mathf.Exp(-6f * Time.deltaTime));
            }
            if (weight <= .001f) return;
            var towards = smoothedAim - head.position;
            var delta = TurnLimited(transform.forward, towards) ;
            var eased = Mathf.SmoothStep(0f, 1f, weight);
            Apply(neck, delta, eased * (1f - HeadShare));
            Apply(head, delta, eased * HeadShare);
        }

        private static Vector3 AimPoint(Transform target)
        {
            var targetAnimator = target.GetComponent<Animator>();
            var targetHead = targetAnimator != null && targetAnimator.isHuman ? targetAnimator.GetBoneTransform(HumanBodyBones.Head) : null;
            return targetHead != null ? targetHead.position : target.position + Vector3.up * 1.5f;
        }

        // The rotation (about the world up axis, then the body's right axis) that takes the body's forward direction
        // to the wanted direction, with the angles clamped.
        private Quaternion TurnLimited(Vector3 bodyForward, Vector3 wanted)
        {
            var flatBody = Vector3.ProjectOnPlane(bodyForward, Vector3.up).normalized;
            var flatWanted = Vector3.ProjectOnPlane(wanted, Vector3.up).normalized;
            if (flatBody.sqrMagnitude < .01f || flatWanted.sqrMagnitude < .01f) return Quaternion.identity;
            var yaw = Mathf.Clamp(Vector3.SignedAngle(flatBody, flatWanted, Vector3.up), -MaxYaw, MaxYaw);
            var pitchDown = Mathf.Atan2(-wanted.y, new Vector2(wanted.x, wanted.z).magnitude) * Mathf.Rad2Deg; // positive when the target is below
            var pitch = Mathf.Clamp(pitchDown, -MaxPitchUp, MaxPitchDown);
            return Quaternion.AngleAxis(yaw, Vector3.up) * Quaternion.AngleAxis(pitch, transform.right);
        }

        private static void Apply(Transform bone, Quaternion delta, float share)
        {
            if (bone == null || share <= 0f) return;
            bone.rotation = Quaternion.Slerp(Quaternion.identity, delta, share) * bone.rotation;
        }
    }
}
