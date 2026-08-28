using System;
using System.Collections;
using System.Collections.Generic;
using NUnit.Framework;

namespace NizamEQanoon.Unity.Tests
{
    public class CourtroomEventAdapterTests
    {
        [Test]
        public void MapsOnlyKnownBackendSpeakersToTheirPresentationEvents()
        {
            Assert.AreEqual(CourtroomEventType.JudgeSpeak, CourtroomEventAdapter.FromReply(new AgentReply { speaker = "judge", text = "Counsel." }).type);
            Assert.AreEqual(CourtroomEventType.LawyerSpeak, CourtroomEventAdapter.FromReply(new AgentReply { speaker = "state_counsel", text = "The State submits." }).type);
        }

        [Test]
        public void EventCarriesPresentationMetadataWithoutChangingLegalContent()
        {
            var courtroomEvent = CourtroomEventAdapter.FromReply(new AgentReply { speaker = "judge", text = "Counsel, proceed." });
            Assert.AreEqual(CourtroomAnimationAction.Speak, courtroomEvent.animation);
            Assert.AreEqual(CourtroomCameraTarget.Judge, courtroomEvent.camera);
            Assert.AreEqual(CourtroomCharacterIds.Judge, courtroomEvent.speakerId);
            Assert.AreEqual("Counsel, proceed.", courtroomEvent.text);
        }

        [Test]
        public void RetryRepeatsThePendingRequestWithoutAdvancingOrDuplicatingTheStudentTurn()
        {
            var backend = new FakeBackend { replies = new Queue<AgentReply>(new[] { null, new AgentReply { speaker = "judge", text = "Counsel, continue." } }) };
            var simulation = new CourtroomSimulation(backend);
            Drain(simulation.LoadCase());

            Drain(simulation.Submit("The CDR is broad-area only."));
            Assert.IsTrue(simulation.CanRetry);
            Assert.AreEqual(1, backend.requests.Count);
            Assert.AreEqual(1, backend.requests[0].transcript.Length);

            Drain(simulation.Retry());
            Assert.IsFalse(simulation.CanRetry);
            Assert.AreEqual(2, backend.requests.Count);
            Assert.AreEqual(1, backend.requests[1].transcript.Length);
            Assert.IsTrue(simulation.CanSubmit);
        }

        [Test]
        public void RetryCanRecoverAFailedInitialCaseLoad()
        {
            var backend = new FakeBackend { loadFailsOnce = true, replies = new Queue<AgentReply>() };
            var simulation = new CourtroomSimulation(backend);

            Drain(simulation.LoadCase());
            Assert.IsTrue(simulation.CanRetry);

            Drain(simulation.Retry());
            Assert.IsFalse(simulation.CanRetry);
            Assert.IsTrue(simulation.CanSubmit);
        }

        private static void Drain(IEnumerator operation)
        {
            while (operation.MoveNext()) if (operation.Current is IEnumerator nested) Drain(nested);
        }

        private sealed class FakeBackend : ICourtroomBackend
        {
            public string CaseId => "ahmed_appeal";
            public string UserSide => "appellant";
            public Queue<AgentReply> replies;
            public bool loadFailsOnce;
            public readonly List<RespondRequest> requests = new List<RespondRequest>();

            public IEnumerator LoadCase(Action<CaseSummary> success, Action<string> failure)
            {
                if (loadFailsOnce) { loadFailsOnce = false; failure("service unavailable"); }
                else success(new CaseSummary { case_id = CaseId, overview = "Case overview", reviewer_approved = true });
                yield break;
            }

            public IEnumerator Respond(RespondRequest body, Action<AgentReply> success, Action<string> failure)
            {
                requests.Add(body);
                var reply = replies.Dequeue();
                if (reply == null) failure("model unavailable"); else success(reply);
                yield break;
            }
        }
    }
}
