using System.IO;
using System.Linq;
using System.Text.RegularExpressions;
using NUnit.Framework;
using UnityEngine;

namespace NizamEQanoon.Unity.Tests
{
    // Witness examination and objections (D-409): the trial state as the service sends it, and the labels the player sees.
    public class TrialObjectionContractTests
    {
        private const string PendingJson = "{\"session_id\":\"s1\",\"stage\":\"examination\",\"examination_phase\":\"chief\","
            + "\"pending_question\":{\"id\":\"chief.identity_leading\",\"asked_by\":\"state_counsel\",\"phase\":\"chief\","
            + "\"text\":\"You saw the appellant clearly, did you not?\",\"window_seconds\":15},"
            + "\"objection_record\":[{\"question_id\":\"chief.residents_hearsay\",\"question\":\"What did the residents tell you?\","
            + "\"phase\":\"chief\",\"by\":\"defence\",\"ground\":\"HEARSAY\",\"outcome\":\"sustained\",\"authority_id\":\"QSO-71\"}]}";

        [Test]
        public void APendingQuestionAndTheObjectionRecordArriveIntact()
        {
            var state = JsonUtility.FromJson<TrialState>(PendingJson);
            Assert.IsTrue(state.HasPendingQuestion);
            Assert.AreEqual("chief", state.examination_phase);
            Assert.AreEqual("state_counsel", state.pending_question.asked_by);
            Assert.AreEqual(15, state.pending_question.window_seconds);
            Assert.AreEqual(1, state.objection_record.Length);
            Assert.AreEqual("sustained", state.objection_record[0].outcome);
            Assert.AreEqual("QSO-71", state.objection_record[0].authority_id);
        }

        // The judgment and the prologue (D-412) as the service sends them.
        private const string JudgedJson = "{\"session_id\":\"s1\",\"stage\":\"complete\",\"judgment\":{\"outcome\":\"acquitted\","
            + "\"headline\":\"Not guilty: acquitted\",\"order\":\"The accused is acquitted under section 265-H(1).\",\"paragraphs\":[\"The burden lay on the prosecution.\"],"
            + "\"findings\":[{\"text\":\"She could not see his face.\",\"effect\":\"defence\",\"points\":3,\"source\":\"testimony\"}],"
            + "\"angles\":[\"identification\"],\"angle_labels\":[\"The identification cannot be trusted\"],\"doubt\":10,\"acquit_at\":8,\"life_at\":4,"
            + "\"authorities\":[{\"id\":\"SC-NAVEED-2021\",\"title\":\"Naveed Asghar v. The State\",\"detail\":\"PLD 2021 SC 600\",\"text\":\"\",\"record_id\":\"ce4ca3e5\"}]},"
            + "\"story\":{\"court\":\"COURT OF THE ADDITIONAL SESSIONS JUDGE, LAHORE\",\"title\":\"THE STATE v. AHMED KHAN\",\"caption\":\"SESSIONS TRIAL\","
            + "\"beats\":[{\"kicker\":\"THE WITNESS\",\"text\":\"One witness.\"}],\"clerk\":\"Order!\",\"opening\":\"Please be seated.\"},"
            + "\"events\":[{\"type\":\"Verdict\",\"speaker_id\":\"judge_01\",\"text\":\"Acquitted.\",\"metadata\":{\"outcome\":\"acquitted\",\"headline\":\"Not guilty: acquitted\",\"doubt\":\"10\"}}]}";

        // The player's own words are shown and spoken as they are sent (D-454), so the reply must not say them a second time.
        [Test]
        public void ThePlayersOwnLineIsFoundInTheReplyAndNothingElseIs()
        {
            TrialEvent Line(string type, string speaker, string text) => new TrialEvent { type = type, speaker_id = speaker, text = text };
            var own = Line("StudentSpeak", "defence_01", "Did you see his face?");
            var reply = new[] { Line("SystemNotice", "system", "Noted."), Line("StudentSpeak", "defence_01", " Did you see his face? "), Line("WitnessSpeak", "witness_01", "No.") };
            Assert.AreEqual(1, CourtroomTrialController.SaidAlready(reply, own));
            Assert.AreEqual(-1, CourtroomTrialController.SaidAlready(reply, null));
            Assert.AreEqual(-1, CourtroomTrialController.SaidAlready(reply, Line("StudentSpeak", "defence_01", "Was it dark?")));
            Assert.AreEqual(-1, CourtroomTrialController.SaidAlready(new[] { Line("LawyerSpeak", "prosecution_01", own.text) }, own));
        }

        [Test]
        public void TheJudgmentAndThePrologueArriveIntact()
        {
            var state = JsonUtility.FromJson<TrialState>(JudgedJson);
            Assert.IsTrue(state.judgment.IsGiven);
            Assert.AreEqual("acquitted", state.judgment.outcome);
            Assert.AreEqual(10, state.judgment.doubt); Assert.AreEqual(8, state.judgment.acquit_at); Assert.AreEqual(4, state.judgment.life_at);
            Assert.AreEqual(3, state.judgment.findings[0].points);
            Assert.AreEqual("PLD 2021 SC 600", state.judgment.authorities[0].detail);
            Assert.IsTrue(state.story.IsTold);
            Assert.AreEqual("THE WITNESS", state.story.beats[0].kicker);
            Assert.AreEqual("Not guilty: acquitted", state.events[0].metadata.headline);
        }

        [Test]
        public void AHearingWithoutAJudgmentOrAStoryReadsAsNeither()
        {
            var state = JsonUtility.FromJson<TrialState>("{\"session_id\":\"s1\",\"stage\":\"examination\"}");
            Assert.IsFalse(state.judgment != null && state.judgment.IsGiven);
            Assert.IsFalse(state.story != null && state.story.IsTold);
        }

        [Test]
        public void TheNarratorAndTheClerkSpeakAndOnlyTheyReadNotices()
        {
            Assert.IsTrue(CourtroomVoiceController.IsVoiced(CourtroomEventType.Verdict));
            Assert.IsTrue(CourtroomVoiceController.IsVoiced(CourtroomEventType.WitnessCalled));
            Assert.AreEqual("NARRATOR", CourtroomCharacterIds.DisplayName(CourtroomCharacterIds.Narrator));
            Assert.AreEqual("NAIB COURT", CourtroomCharacterIds.DisplayName(CourtroomCharacterIds.Clerk));
        }

        [Test]
        public void NoQuestionPendingReadsAsNoneThoughJsonUtilityFillsTheField()
        {
            var state = JsonUtility.FromJson<TrialState>("{\"session_id\":\"s1\",\"stage\":\"examination\",\"examination_phase\":\"cross\",\"pending_question\":null}");
            Assert.IsNotNull(state.pending_question);
            Assert.IsFalse(state.HasPendingQuestion);
        }

        [Test]
        public void EveryGroundTheServiceOffersHasAPlainLabelAndAnUrduLabel()
        {
            var urduKeys = File.ReadAllLines(Path.Combine(Application.dataPath, "Scripts", "CourtroomUrduLabels.cs"))
                .Select(line => Regex.Match(line, "^\\s*\\[\"(.+?)\"\\] = ")).Where(match => match.Success).Select(match => match.Groups[1].Value).ToList();
            foreach (var ground in new[] { "LEADING", "HEARSAY", "SPECULATION", "IRRELEVANT", "ARGUMENTATIVE", "BEYOND_SCOPE", "INADMISSIBLE" })
            {
                var label = CourtroomTrialController.GroundLabel(ground);
                Assert.AreNotEqual(ground, label, ground);
                CollectionAssert.Contains(urduKeys, label, ground);
            }
            CollectionAssert.Contains(urduKeys, "LET IT STAND");
        }

        // The live hearing (D-429): what the service sends for a role, a length, a ruling asked of the Judge and a law named.
        private const string LiveJson = "{\"session_id\":\"s1\",\"stage\":\"examination\",\"role\":\"judge\",\"length\":\"long\",\"witness_id\":\"witness_03\","
            + "\"cast\":[{\"id\":\"witness_03\",\"name\":\"Dr. Farhan Siddiqui\",\"called_as\":\"PW-3\",\"side\":\"prosecution\",\"state\":\"in_box\"}],"
            + "\"ruling_request\":{\"by\":\"defence_01\",\"ground\":\"HEARSAY\",\"line\":\"Objection, my lord.\",\"question_id\":\"q1\"},"
            + "\"law_cards\":[{\"id\":\"QSO-71\",\"title\":\"Oral evidence must be direct\",\"detail\":\"Article\",\"text\":\"Words.\",\"record_id\":\"r1\"}],"
            + "\"available_actions\":[{\"type\":\"RULE\",\"subtypes\":[\"SUSTAINED\",\"OVERRULED\"],\"enabled\":true},{\"type\":\"STRIKE\",\"enabled\":false,\"note\":\"Nothing to strike.\"}]}";

        [Test]
        public void ALiveHearingArrivesWithItsRoleCastRulingAndLaw()
        {
            var state = JsonUtility.FromJson<TrialState>(LiveJson);
            Assert.IsTrue(state.IsJudge); Assert.AreEqual("long", state.length);
            Assert.AreEqual(CourtroomCharacterIds.Judge, state.PlayerId);
            Assert.IsTrue(state.HasRulingRequest); Assert.AreEqual("HEARSAY", state.ruling_request.ground);
            Assert.AreEqual("r1", state.law_cards[0].record_id);
            CollectionAssert.AreEqual(new[] { "SUSTAINED", "OVERRULED" }, state.Option("RULE").subtypes);
            Assert.IsFalse(state.Option("STRIKE").enabled); Assert.AreEqual("Nothing to strike.", state.Option("STRIKE").note);
            Assert.IsNull(state.Option("PRONOUNCE"));
            // JsonUtility fills absent objects, so nothing asked must still read as nothing asked.
            var quiet = JsonUtility.FromJson<TrialState>("{\"session_id\":\"s1\",\"stage\":\"examination\"}");
            Assert.IsFalse(quiet.HasRulingRequest); Assert.IsFalse(quiet.IsJudge);
            Assert.AreEqual(CourtroomCharacterIds.Defence, quiet.PlayerId);
        }

        [Test]
        public void YouAreWhicheverPartYouTakeAndWitnessesGoByTheirNames()
        {
            try
            {
                CourtroomCharacterIds.UseCast(JsonUtility.FromJson<TrialState>(LiveJson).cast);
                Assert.AreEqual("DR. FARHAN SIDDIQUI, PW-3", CourtroomCharacterIds.DisplayName(CourtroomCharacterIds.WitnessDoctor));
                Assert.IsTrue(CourtroomCharacterIds.IsWitness("witness_05")); Assert.IsFalse(CourtroomCharacterIds.IsWitness(null));
                foreach (var role in TrialSetup.Roles)
                {
                    CourtroomCharacterIds.Player = CourtroomCharacterIds.ForRole(role);
                    var named = new[] { CourtroomCharacterIds.Judge, CourtroomCharacterIds.Prosecution, CourtroomCharacterIds.Defence }.Select(CourtroomCharacterIds.DisplayName).ToArray();
                    Assert.AreEqual(1, named.Count(name => name == "YOU"), role);
                    Assert.AreEqual("YOU", CourtroomCharacterIds.DisplayName(CourtroomCharacterIds.Player), role);
                }
                CourtroomCharacterIds.Player = CourtroomCharacterIds.Prosecution;
                Assert.AreEqual("DEFENCE COUNSEL", CourtroomCharacterIds.DisplayName(CourtroomCharacterIds.Defence));
            }
            finally { CourtroomCharacterIds.Player = CourtroomCharacterIds.Defence; CourtroomCharacterIds.UseCast(null); }
        }

        [Test]
        public void ASetupThatIsNotOfferedFallsBackToTheFirst()
        {
            var had = PlayerPrefs.HasKey(TrialSetup.RoleKey); var kept = PlayerPrefs.GetString(TrialSetup.RoleKey, "");
            try
            {
                PlayerPrefs.SetString(TrialSetup.RoleKey, "judge"); Assert.AreEqual("judge", TrialSetup.SelectedRole);
                PlayerPrefs.SetString(TrialSetup.RoleKey, "juror"); Assert.AreEqual("defence", TrialSetup.SelectedRole);
            }
            finally { if (had) PlayerPrefs.SetString(TrialSetup.RoleKey, kept); else PlayerPrefs.DeleteKey(TrialSetup.RoleKey); }
        }

        [Test]
        public void SceneDetailIsSuggestedFromTheGraphicsMemory()
        {
            Assert.AreEqual(new Vector2Int(1600, 720), CourtroomQuality.PhoneSize(new Vector2Int(2400, 1080), 0));
            Assert.AreEqual(new Vector2Int(2400, 1080), CourtroomQuality.PhoneSize(new Vector2Int(2400, 1080), 2));
            Assert.AreEqual(new Vector2Int(1280, 720), CourtroomQuality.PhoneSize(new Vector2Int(1280, 720), 2), "never more than the screen has");
            Assert.AreEqual(0, CourtroomQuality.Suggested(512, "any"));
            Assert.AreEqual(1, CourtroomQuality.Suggested(2048, "any"));
            Assert.AreEqual(2, CourtroomQuality.Suggested(8192, "NVIDIA GeForce RTX 3060"));
            Assert.AreEqual(1, CourtroomQuality.Suggested(7862, "AMD Radeon(TM) Graphics"), "a processor's own graphics borrows the computer's memory");
        }

        [Test]
        public void ASpeakerIsNamedOnceWhenTheRoleIsTheName()
        {
            Assert.AreEqual("STATE COUNSEL", CourtroomPresentation.SpeakerLine(CourtroomCharacterIds.Prosecution));
            Assert.AreEqual("WITNESS", CourtroomPresentation.SpeakerLine(CourtroomCharacterIds.Witness));
            Assert.AreEqual("THE COURT  ·  Presiding Judge", CourtroomPresentation.SpeakerLine(CourtroomCharacterIds.Judge));
            Assert.AreEqual("YOU  ·  Defence Counsel", CourtroomPresentation.SpeakerLine(CourtroomCharacterIds.Defence));
        }

        [Test]
        public void TheSidePanelNamesTheAccusedsExaminationAndTheSummingUpWhileTheyPlay()
        {
            StringAssert.Contains("THE ACCUSED IS EXAMINED", CourtroomPresentation.BeatHeading("statement_342"));
            StringAssert.Contains("SUMMING UP", CourtroomPresentation.BeatHeading("summing_up"));
            Assert.IsNull(CourtroomPresentation.BeatHeading("judgment"));
            Assert.IsNull(CourtroomPresentation.BeatHeading(null));
        }

        [Test]
        public void TheTrialCaseFileIsTheTrialsOwnAndSplitsIntoItsTabs()
        {
            var story = new TrialStory { title = "THE STATE v. AHMED KHAN", court = "COURT OF THE ADDITIONAL SESSIONS JUDGE, LAHORE", caption = "SESSIONS TRIAL",
                briefing = new TrialBriefing { summary = "Charged under section 302.", record = new[] { "Motive: a debt.", "A line with no label." },
                    disputes = new[] { "Is the chain complete?" }, witness = "Sana Tariq (PW-1).", task = "You appear for the accused." } };
            var text = CaseFileFormatter.FormatTrial(story);
            int At(string heading) => text.IndexOf($"<b>{heading}</b>", System.StringComparison.Ordinal);
            Assert.That(At("CASE SUMMARY"), Is.LessThan(At("TRIAL RECORD")));
            Assert.That(At("TRIAL RECORD"), Is.LessThan(At("KEY DISPUTES")));
            Assert.That(At("KEY DISPUTES"), Is.LessThan(At("CURRENT WITNESS")));
            Assert.That(At("CURRENT WITNESS"), Is.LessThan(At("YOUR TASK")));
            StringAssert.Contains("<b>Motive</b>: a debt.", text);
            StringAssert.Contains("01  Is the chain complete?", text);
            StringAssert.DoesNotContain("APPEAL", text.ToUpperInvariant());
            Assert.IsNull(CaseFileFormatter.FormatTrial(new TrialStory { title = "X" }));
        }

        [Test]
        public void AToggleShowsEveryOptionAndOnlyTheCurrentOneInBrass()
        {
            var text = CourtroomPresentation.Segments(new[] { "LOW", "MEDIUM", "HARD" }, 1);
            StringAssert.Contains("<b><color=#D4A557>MEDIUM</color></b>", text);
            Assert.AreEqual(1, Regex.Matches(text, "#D4A557").Count);
            foreach (var option in new[] { "LOW", "HARD" }) StringAssert.Contains(">" + option + "<", text);
        }
    }
}
