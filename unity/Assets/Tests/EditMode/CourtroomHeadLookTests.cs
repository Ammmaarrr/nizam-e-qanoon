using NUnit.Framework;
using UnityEngine;

namespace NizamEQanoon.Unity.Tests
{
    // The judge's root faces the back wall (+z) while his model, turned 180 degrees under it, faces into the court (-z).
    // The head must be aimed from where the face really points, not from the root's forward.
    public sealed class CourtroomHeadLookTests
    {
        private GameObject root;
        private Transform leftLeg, rightLeg;

        [SetUp]
        public void SetUp()
        {
            root = new GameObject("Judge root"); // forward = +z, faces away from the court
            var model = new GameObject("Model").transform; model.SetParent(root.transform, false); model.Rotate(0f, 180f, 0f, Space.Self);
            // In the model's own space the body faces +z, so its right leg is on +x; the 180 degree turn puts it at world -x.
            leftLeg = new GameObject("Left leg").transform; leftLeg.SetParent(model, false); leftLeg.localPosition = new Vector3(-.1f, .9f, 0f);
            rightLeg = new GameObject("Right leg").transform; rightLeg.SetParent(model, false); rightLeg.localPosition = new Vector3(.1f, .9f, 0f);
        }

        [TearDown] public void TearDown() => Object.DestroyImmediate(root);

        private Vector3 Face() => CourtroomHeadLook.BodyForward(leftLeg.position, rightLeg.position);

        [Test]
        public void BodyForwardIsWhereTheFaceIsNotTheRootForward()
        {
            Assert.Greater(Vector3.Dot(root.transform.forward, Vector3.forward), .99f, "the root faces the back wall");
            Assert.Less(Vector3.Dot(Face(), Vector3.forward), -.99f, "his face points into the court");
        }

        [Test]
        public void TargetOnHisLeftTurnsLeft()
        {
            var left = leftLeg.position.x > rightLeg.position.x ? Vector3.right : Vector3.left; // his left in the world
            var desired = CourtroomHeadLook.DesiredFace(Face(), Face() * 5f + left * 2f);
            Assert.Greater(Vector3.Dot(desired, left), .2f);
            Assert.Greater(Vector3.Dot(desired, Face()), .7f, "still mostly facing forward");
        }

        [Test]
        public void TargetOnHisRightTurnsRight()
        {
            var right = rightLeg.position.x > leftLeg.position.x ? Vector3.right : Vector3.left;
            var desired = CourtroomHeadLook.DesiredFace(Face(), Face() * 5f + right * 2f);
            Assert.Greater(Vector3.Dot(desired, right), .2f);
        }

        [Test]
        public void LowerTargetTurnsDownAndIsClamped()
        {
            var desired = CourtroomHeadLook.DesiredFace(Face(), Face() * 3f + Vector3.down * 1f);
            Assert.Less(desired.y, -.05f);
            var steep = CourtroomHeadLook.DesiredFace(Face(), Face() * .5f + Vector3.down * 5f);
            Assert.GreaterOrEqual(steep.y, -Mathf.Sin(CourtroomHeadLook.MaxPitchDown * Mathf.Deg2Rad) - .001f);
        }

        [Test]
        public void SidewaysTurnIsLimited()
        {
            var behindHim = CourtroomHeadLook.DesiredFace(Face(), -Face() * 5f + Vector3.right);
            Assert.GreaterOrEqual(Vector3.Dot(behindHim, Face()), Mathf.Cos(CourtroomHeadLook.MaxYaw * Mathf.Deg2Rad) - .001f);
        }
    }
}
