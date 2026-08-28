using UnityEngine;

namespace NizamEQanoon.Unity
{
    public sealed class CourtroomCameraController : MonoBehaviour
    {
        private Transform judge;
        private Transform focus;
        public CourtroomCameraTarget CurrentTarget { get; private set; } = CourtroomCameraTarget.WideCourtroom;

        private Transform defence;
        private Transform prosecution;
        private Transform witness;
        private Transform accused;
        private Transform wide;
        private Transform evidence;
        private Transform desiredCamera;

        public void Initialize(Transform judgeTarget, Transform defenceTarget, Transform prosecutionTarget, Transform witnessTarget)
            => Initialize(judgeTarget, defenceTarget, prosecutionTarget, witnessTarget, witnessTarget, null, null, null, null, null, null);

        public void Initialize(Transform judgeTarget, Transform defenceTarget, Transform prosecutionTarget, Transform witnessTarget, Transform accusedTarget,
            Transform judgeCamera, Transform defenceCamera, Transform prosecutionCamera, Transform witnessCamera, Transform accusedCamera, Transform wideCamera)
        {
            judge = judgeTarget; defence = defenceTarget; prosecution = prosecutionTarget; witness = witnessTarget;
            accused = accusedTarget; wide = wideCamera; evidence = judgeCamera;
            judgeView = judgeCamera; defenceView = defenceCamera; prosecutionView = prosecutionCamera; witnessView = witnessCamera; accusedView = accusedCamera;
        }
        public void SetEvidenceTarget(Transform target) => evidence = target;
        private Transform judgeView;
        private Transform defenceView;
        private Transform prosecutionView;
        private Transform witnessView;
        private Transform accusedView;

        private void LateUpdate()
        {
            if (Camera.main == null) return;
            if (desiredCamera != null) Camera.main.transform.position = Vector3.Lerp(Camera.main.transform.position, desiredCamera.position, Time.deltaTime * 3f);
            if (focus != null) Camera.main.transform.rotation = Quaternion.Slerp(Camera.main.transform.rotation, Quaternion.LookRotation(focus.position + Vector3.up - Camera.main.transform.position), Time.deltaTime * 4f);
        }

        public void Focus(CourtroomCameraTarget target)
        {
            CurrentTarget = target;
            focus = target == CourtroomCameraTarget.Defence ? defence
                : target == CourtroomCameraTarget.Prosecution ? prosecution
                : target == CourtroomCameraTarget.Witness ? witness
                : target == CourtroomCameraTarget.Accused ? accused
                : target == CourtroomCameraTarget.Evidence ? evidence
                : target == CourtroomCameraTarget.Judge ? judge : wide;
            desiredCamera = target == CourtroomCameraTarget.Defence ? defenceView : target == CourtroomCameraTarget.Prosecution ? prosecutionView
                : target == CourtroomCameraTarget.Witness ? witnessView : target == CourtroomCameraTarget.Accused ? accusedView
                : target == CourtroomCameraTarget.Evidence ? judgeView : target == CourtroomCameraTarget.Judge ? judgeView : wide;
        }
    }
}
