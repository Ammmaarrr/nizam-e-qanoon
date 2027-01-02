using NUnit.Framework;
using UnityEngine;
using UnityEngine.Networking;

namespace NizamEQanoon.Unity.Tests
{
    // D-435: the court speaks bilingually unless the player asks otherwise, and every request about a hearing says so.
    public sealed class CourtLanguageTests
    {
        private string saved;
        [SetUp] public void Keep() { saved = PlayerPrefs.HasKey(CourtLanguage.Key) ? PlayerPrefs.GetString(CourtLanguage.Key) : null; PlayerPrefs.DeleteKey(CourtLanguage.Key); }
        [TearDown] public void PutBack() { if (saved == null) PlayerPrefs.DeleteKey(CourtLanguage.Key); else PlayerPrefs.SetString(CourtLanguage.Key, saved); PlayerPrefs.Save(); }

        [Test]
        public void TheCourtIsBilingualUntilThePlayerChooses()
        {
            Assert.AreEqual("mixed", CourtLanguage.Selected);
            PlayerPrefs.SetString(CourtLanguage.Key, "klingon");
            Assert.AreEqual("mixed", CourtLanguage.Selected);
        }

        [Test]
        public void AChoiceIsKeptAnnouncedAndSent()
        {
            var told = 0; void Hear() => told++;
            CourtLanguage.Changed += Hear;
            try { CourtLanguage.Index = 1; } finally { CourtLanguage.Changed -= Hear; }
            Assert.AreEqual(1, told);
            using var request = UnityWebRequest.Get("http://127.0.0.1/sessions");
            CourtLanguage.On(request);
            Assert.AreEqual("ur", request.GetRequestHeader("X-Court-Language"));
            Assert.AreEqual(CourtLanguage.Codes.Length, CourtLanguage.Names.Length);
        }
    }
}
