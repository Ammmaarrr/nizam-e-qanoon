namespace NizamEQanoon.Unity
{
    // Heights and offsets shared by the runtime set dressing, the bootstrap and the opening sequence, so a change to the
    // judge's platform is made in one place. Phase 2 of the visual polish lowered the platform behind the bench.
    public static class CourtroomLayout
    {
        public const float OldJudgePlatformY = 1.71f;
        public const float JudgePlatformY = 1.33f;
        public const float JudgeSeatRise = .45f;                                 // seat top above the platform
        public const float JudgeSeatTopY = JudgePlatformY + JudgeSeatRise;
        public const float JudgeDrop = OldJudgePlatformY - JudgePlatformY;      // how far everything aimed at the judge moved down
        public const float ChairShiftBack = -.10f;                              // judges' chairs stand 10 cm further from the panelling
    }
}
