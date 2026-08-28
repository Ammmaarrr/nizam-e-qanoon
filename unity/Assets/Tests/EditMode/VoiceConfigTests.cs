using NUnit.Framework;
using System.Linq;

namespace NizamEQanoon.Unity.Tests
{
    public class VoiceConfigTests
    {
        [Test]
        public void VoiceDefaultsKeepServicesOptionalAndProvidePakistaniEnglish()
        {
            var config = CourtroomVoiceConfig.Load();

            Assert.AreEqual("en-PK", config.language);
            Assert.Greater(config.timeoutSeconds, 0);
            Assert.IsNotEmpty(config.characterVoices);
            CollectionAssert.AreEquivalent(new[] { "judge_01", "defence_01", "prosecutor_01", "witness_01" }, config.characterVoices.Select(profile => profile.characterId));
            Assert.AreEqual("en_US-lessac-medium", config.characterVoices.Single(profile => profile.characterId == "judge_01").voice);
            Assert.IsFalse(config.sttUrl != null && config.sttUrl.Contains("key="));
            Assert.IsFalse(config.ttsUrl != null && config.ttsUrl.Contains("key="));
        }
    }
}
