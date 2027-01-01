using NUnit.Framework;
using UnityEngine;

namespace NizamEQanoon.Unity.Tests
{
    // The render probe is a diagnostic: without its file on the device it must change nothing, and the
    // mobile quality path must follow the platform so the desktop look stays as it was.
    public class RenderProbeTests
    {
        [Test]
        public void WithoutAProbeFileNoSwitchIsSet()
        {
            Assert.IsFalse(CourtroomRenderProbe.TryFlag("ao", out _));
            Assert.IsFalse(CourtroomRenderProbe.TryNumber("near", out _));
            Assert.IsFalse(CourtroomRenderProbe.TryVector("j1pos", out _));
        }

        [Test]
        public void MobileQualityFollowsThePlatformByDefault()
        {
            Assert.AreEqual(Application.isMobilePlatform, CourtroomRenderProbe.MobileQuality);
        }

        [Test]
        public void JudgeBenchViewKeepsTheJudgeAboveTheDialoguePanelDefaults()
        {
            // Closer than the old (0, 2.6, 0.9) and still in front of the bench at z ~ 6.
            var position = CourtroomCameraController.JudgeBenchPosition;
            Assert.AreEqual(0f, position.x, 1e-4f);
            Assert.Greater(position.z, 2f);
            Assert.Less(position.z, 4f);
            Assert.Greater(CourtroomCameraController.JudgeBenchLook.z, 5.5f);
        }

        [Test]
        public void FaceFramingLookPutsTheHeadAboveCentreByTheOffset()
        {
            var camera = CourtroomCameraController.JudgeBenchPosition; var head = new Vector3(0f, 2.9f, 6f);
            Assert.AreEqual(head, CourtroomCameraController.FaceFramingLook(camera, head, 60f, 0f));
            var look = CourtroomCameraController.FaceFramingLook(camera, head, 60f, CourtroomCameraController.JudgeFaceHeightOffset);
            Assert.AreEqual(head.x, look.x, 1e-4f);
            Assert.Less(look.y, head.y); // looking below the head puts the head above the centre of the frame
            Assert.Greater(CourtroomCameraController.JudgeFaceHeightOffset, .24f); // higher than the other speakers, so the portrait leaves the frame
        }
    }
}
