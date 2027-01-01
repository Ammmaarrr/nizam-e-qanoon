using UnityEngine;

namespace NizamEQanoon.Unity
{
    // Turns a humanoid's head (and a little of the neck) towards a person of interest after the body clip has played, so a
    // judge who speaks or listens is seen looking at the advocate or witness. Small, slow movements only: the turn is
    // limited to about 35 degrees sideways and a few degrees up or down, and fades in and out over about 0.6 s.
    //
    // The direction the body faces is taken from the hips (the left and right upper-leg bones), never from the root
    // transform: the judge's model is turned 180 degrees under his root, so the root's forward points at the back wall
    // while his face points into the court. The head is aimed at the wanted direction itself (measured from where his
    // face really points now), so a clip that bows his head does not add a second, fixed offset.
    public sealed class CourtroomHeadLook : MonoBehaviour
    {
        public const float MaxYaw = 35f, MaxPitchUp = 8f, MaxPitchDown = 18f, FadeSeconds = .6f;
        public const float NeckShare = .35f;
        private Animator animator;
        private Transform head, neck, leftLeg, rightLeg;
        private Vector3 faceLocal; private bool calibrated;
        private float weight;
        private Vector3 smoothedAim;
        public Transform Target { get; set; }

        private void Awake() => animator = GetComponent<Animator>();

        private void LateUpdate()
        {
            if (animator == null || !animator.isHuman) return;
            if (head == null)
            {
                head = animator.GetBoneTransform(HumanBodyBones.Head); neck = animator.GetBoneTransform(HumanBodyBones.Neck);
                leftLeg = animator.GetBoneTransform(HumanBodyBones.LeftUpperLeg); rightLeg = animator.GetBoneTransform(HumanBodyBones.RightUpperLeg);
            }
            if (head == null || leftLeg == null || rightLeg == null) return;
            var bodyForward = BodyForward(leftLeg.position, rightLeg.position);
            if (!calibrated) { faceLocal = head.InverseTransformDirection(bodyForward); calibrated = true; } // the head starts out facing the way the body does
            weight = Mathf.MoveTowards(weight, Target != null ? 1f : 0f, Time.deltaTime / FadeSeconds);
            if (Target != null)
            {
                var aim = AimPoint(Target);
                smoothedAim = weight <= .001f ? aim : Vector3.Lerp(smoothedAim, aim, 1f - Mathf.Exp(-6f * Time.deltaTime));
            }
            if (weight <= .001f) return;
            var desired = DesiredFace(bodyForward, smoothedAim - head.position);
            var eased = Mathf.SmoothStep(0f, 1f, weight);
            if (neck != null)
            {
                var neckTurn = Quaternion.FromToRotation(head.TransformDirection(faceLocal), desired);
                neck.rotation = Quaternion.Slerp(Quaternion.identity, neckTurn, eased * NeckShare) * neck.rotation;
            }
            var headTurn = Quaternion.FromToRotation(head.TransformDirection(faceLocal), desired);
            head.rotation = Quaternion.Slerp(Quaternion.identity, headTurn, eased) * head.rotation;
        }

        private static Vector3 AimPoint(Transform target)
        {
            var targetAnimator = target.GetComponent<Animator>();
            var targetHead = targetAnimator != null && targetAnimator.isHuman ? targetAnimator.GetBoneTransform(HumanBodyBones.Head) : null;
            return targetHead != null ? targetHead.position : target.position + Vector3.up * 1.5f;
        }

        // The horizontal direction a body faces, from its left and right upper-leg positions (its right-hand side runs from
        // the left leg to the right leg; forward is that side turned a quarter turn about the up axis).
        public static Vector3 BodyForward(Vector3 leftUpperLeg, Vector3 rightUpperLeg)
        {
            var side = Vector3.ProjectOnPlane(rightUpperLeg - leftUpperLeg, Vector3.up);
            return side.sqrMagnitude < 1e-6f ? Vector3.forward : Vector3.Cross(side.normalized, Vector3.up);
        }

        // The direction the face should point: towards "wanted", but no more than MaxYaw from the body's facing sideways
        // and within MaxPitchUp / MaxPitchDown of level.
        public static Vector3 DesiredFace(Vector3 bodyForward, Vector3 wanted)
        {
            var flatBody = Vector3.ProjectOnPlane(bodyForward, Vector3.up).normalized;
            var flatWanted = Vector3.ProjectOnPlane(wanted, Vector3.up);
            if (flatBody.sqrMagnitude < .01f) return bodyForward;
            if (flatWanted.sqrMagnitude < 1e-4f) return flatBody;
            var yaw = Mathf.Clamp(Vector3.SignedAngle(flatBody, flatWanted.normalized, Vector3.up), -MaxYaw, MaxYaw);
            var elevation = Mathf.Clamp(Mathf.Atan2(wanted.y, flatWanted.magnitude) * Mathf.Rad2Deg, -MaxPitchDown, MaxPitchUp);
            var level = Quaternion.AngleAxis(yaw, Vector3.up) * flatBody;
            var radians = elevation * Mathf.Deg2Rad;
            return level * Mathf.Cos(radians) + Vector3.up * Mathf.Sin(radians);
        }
    }
}
