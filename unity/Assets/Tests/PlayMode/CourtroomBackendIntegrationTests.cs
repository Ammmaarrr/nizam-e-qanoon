using System.Collections;
using System.Collections.Generic;
using NUnit.Framework;
using UnityEngine.TestTools;

namespace NizamEQanoon.Unity.Tests
{
    public class CourtroomBackendIntegrationTests
    {
        [UnityTest]
        public IEnumerator LoadsTheExistingCaseAndMapsItsBackendReplyToPresentationEvents()
        {
            var events = new List<CourtroomEvent>();
            var simulation = new CourtroomSimulation(new BackendClient());
            simulation.EventRaised += events.Add;

            yield return simulation.LoadCase();
            Assert.IsTrue(events.Exists(item => item.type == CourtroomEventType.CourtStart));

            yield return simulation.Submit("The CDR is broad-area only and does not place Ahmed inside the office.");
            Assert.IsTrue(events.Exists(item => item.type == CourtroomEventType.StudentSpeak));
            Assert.IsTrue(events.Exists(item => item.type == CourtroomEventType.JudgeSpeak));
        }
    }
}
