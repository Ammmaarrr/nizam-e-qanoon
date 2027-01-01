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
    }
}
