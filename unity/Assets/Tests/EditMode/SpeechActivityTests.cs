using NUnit.Framework;
using UnityEngine;

namespace NizamEQanoon.Unity.Tests
{
    public class SpeechActivityTests
    {
        private static SpeechActivity Hear(params (float seconds, float loudness)[] parts)
        {
            var activity = new SpeechActivity(); var random = new System.Random(3);
            foreach (var (seconds, loudness) in parts)
            {
                var samples = new float[(int)(seconds * SpeechActivity.Rate)];
                for (var index = 0; index < samples.Length; index++) samples[index] = loudness * ((float)random.NextDouble() * 2f - 1f);
                activity.Feed(samples, samples.Length);
            }
            return activity;
        }

        [Test]
        public void AQuietRoomIsNotSpeech() => Assert.IsFalse(Hear((5f, .005f)).HasSpeech);

        [Test]
        public void ASteadyFanIsNotSpeech() => Assert.IsFalse(Hear((6f, .04f)).HasSpeech);

        [Test]
        public void SpeechIsFoundWithItsPauseAfterIt()
        {
            var activity = Hear((1f, .01f), (2f, .3f), (1.5f, .01f));
            Assert.IsTrue(activity.HasSpeech);
            Assert.AreEqual(1f, activity.FirstSpeech / (float)SpeechActivity.Rate, .05f);
            Assert.AreEqual(2f, activity.Spoken, .1f);
            Assert.AreEqual(1.5f, activity.Silence, .1f);
        }

        [Test]
        public void AClickIsNotSpeech() => Assert.IsFalse(Hear((1f, .005f), (.04f, .8f), (1f, .005f)).HasSpeech);
    }
}
