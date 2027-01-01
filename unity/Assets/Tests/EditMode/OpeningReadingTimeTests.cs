using NUnit.Framework;

namespace NizamEQanoon.Unity.Tests
{
    // A line of the opening that is not spoken stays on screen for its reading time (the prologue's rule), unless skipped.
    public sealed class OpeningReadingTimeTests
    {
        [Test]
        public void ShortLinesGetAtLeastThreeAndAHalfSeconds() => Assert.AreEqual(3.5f, CourtroomOpeningSequence.ReadingSeconds("Not guilty."), .001f);

        [Test]
        public void LongLinesGetAtMostSixteenSeconds() => Assert.AreEqual(16f, CourtroomOpeningSequence.ReadingSeconds(string.Join(" ", System.Linq.Enumerable.Repeat("word", 100))), .001f);

        [Test]
        public void ALineOfTwentySixWordsGetsTenSeconds()
            => Assert.AreEqual(10f, CourtroomOpeningSequence.ReadingSeconds(string.Join(" ", System.Linq.Enumerable.Repeat("word", 26))), .001f);

        [Test]
        public void EmptyAndNullLinesUseTheMinimum()
        {
            Assert.AreEqual(3.5f, CourtroomOpeningSequence.ReadingSeconds(""), .001f);
            Assert.AreEqual(3.5f, CourtroomOpeningSequence.ReadingSeconds(null), .001f);
        }

        [Test]
        public void TheHoldCountsDownAsTheLineStaysOnScreen()
        {
            var text = string.Join(" ", System.Linq.Enumerable.Repeat("word", 26)); // 10 s
            Assert.AreEqual(10f, CourtroomOpeningSequence.RemainingHold(text, 0f, false), .001f);
            Assert.AreEqual(4f, CourtroomOpeningSequence.RemainingHold(text, 6f, false), .001f);
            Assert.AreEqual(0f, CourtroomOpeningSequence.RemainingHold(text, 12f, false), .001f);
        }

        [Test]
        public void SkippingEndsTheHoldAtOnce() => Assert.AreEqual(0f, CourtroomOpeningSequence.RemainingHold("a line of several words that would otherwise be held", 0f, true));
    }
}
