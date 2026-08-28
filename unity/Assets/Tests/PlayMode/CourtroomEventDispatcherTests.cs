using System.Collections;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.TestTools;

namespace NizamEQanoon.Unity.Tests
{
    public class CourtroomEventDispatcherTests
    {
        [UnityTest]
        public IEnumerator ImportedJudgePrefabMapsLogicalSpeakAndGavelActions()
        {
            var prefab = Resources.Load<GameObject>("Prefabs/Characters/JudgePrefab");
            Assert.IsNotNull(prefab);
            var judge = Object.Instantiate(prefab);
            yield return null;

            var character = judge.GetComponent<CourtroomCharacterController>();
            var binding = judge.GetComponent<JudgeAnimationBinding>();
            Assert.IsNotNull(character);
            Assert.IsNotNull(binding);
            var animator = judge.GetComponent<Animator>();
            Assert.IsNotNull(animator);
            Assert.GreaterOrEqual(animator.runtimeAnimatorController.animationClips.Length, 7);
            character.Play(CourtroomAnimationAction.Speak);
            Assert.AreEqual("Judge_Speak", binding.LastClipName);
            character.Play(CourtroomAnimationAction.Gavel);
            Assert.AreEqual("Judge_Gavel", binding.LastClipName);
            Object.Destroy(judge);
        }

        [UnityTest]
        public IEnumerator PrototypeBuildsTheNamedCourtroomAndPlaceholderRoles()
        {
            yield return null;

            Assert.IsNotNull(Object.FindFirstObjectByType<CourtroomBootstrap>());
            Assert.IsNotNull(GameObject.Find("Judge Bench"));
            Assert.IsNotNull(GameObject.Find("Defence Table"));
            Assert.IsNotNull(GameObject.Find("Prosecution Table"));
            Assert.IsNotNull(GameObject.Find("Witness Stand"));
            Assert.IsNotNull(GameObject.Find("Accused Area"));
            Assert.IsNotNull(GameObject.Find("Court Entrance"));
            Assert.IsNotNull(GameObject.Find("Gallery Left"));
            Assert.IsNotNull(GameObject.Find("Judge").GetComponent<CourtroomCharacterController>());
            Assert.IsNotNull(GameObject.Find("Witness").GetComponent<CourtroomCharacterController>());
            Assert.IsNotNull(Resources.Load<GameObject>("Prefabs/Characters/DefenceLawyerPrefab"));
            Assert.IsNotNull(Resources.Load<GameObject>("Prefabs/Characters/ProsecutorPrefab"));
            Assert.IsNotNull(Resources.Load<GameObject>("Prefabs/Characters/WitnessPrefab"));
            Assert.IsNotNull(Resources.Load<GameObject>("Prefabs/Characters/AccusedPrefab"));
            Assert.IsNotNull(Object.FindFirstObjectByType<EvidencePresentationController>());
        }

        [UnityTest]
        public IEnumerator DispatchesSimulatedEventsToCharacterCameraAndDialogue()
        {
            var root = new GameObject("Event test root");
            var judge = CreateCharacter("Judge", CourtroomCharacterIds.Judge);
            var witness = CreateCharacter("Witness", CourtroomCharacterIds.Witness);
            var prosecution = CreateCharacter("Prosecution", CourtroomCharacterIds.Prosecution);
            var animation = root.AddComponent<CourtroomAnimationController>(); animation.Initialize(new[] { judge, witness, prosecution });
            var camera = root.AddComponent<CourtroomCameraController>(); camera.Initialize(judge.transform, null, prosecution.transform, witness.transform);
            var simulation = new CourtroomSimulation(new NoopBackend());
            var presentation = root.AddComponent<CourtroomPresentation>(); presentation.Initialize(simulation);
            var dispatcher = root.AddComponent<CourtroomEventDispatcher>(); dispatcher.Initialize(simulation, animation, camera, presentation);

            foreach (var courtroomEvent in CourtroomEventFixtures.DemoSequence()) dispatcher.Dispatch(courtroomEvent);

            Assert.AreEqual(CourtroomEventType.CourtAdjourned, presentation.LastEvent.type);
            Assert.AreEqual(CourtroomCameraTarget.WideCourtroom, camera.CurrentTarget);
            Assert.AreEqual(CourtroomAnimationAction.Gavel, judge.CurrentAction);
            Object.Destroy(root); Object.Destroy(judge.gameObject); Object.Destroy(witness.gameObject); Object.Destroy(prosecution.gameObject);
            yield return null;
        }

        [UnityTest]
        public IEnumerator WitnessMovesBetweenNamedCourtroomPositions()
        {
            var root = new GameObject("Position test root");
            var positions = root.AddComponent<CourtroomPositions>();
            positions.Create(CourtroomPositionId.WitnessSeat, Vector3.zero);
            positions.Create(CourtroomPositionId.WitnessStand, new Vector3(1f, 0f, 0f));
            var witness = new GameObject("Witness").AddComponent<CourtroomCharacterController>();
            witness.Initialize(CourtroomCharacterIds.Witness, CourtroomCharacterRole.Witness, positions, CourtroomPositionId.WitnessSeat);

            witness.MoveTo(CourtroomPositionId.WitnessStand, CourtroomAnimationAction.Stand);
            yield return new WaitForSeconds(.6f);

            Assert.AreEqual(CourtroomPositionId.WitnessStand, witness.CurrentPosition);
            Assert.Less(Vector3.Distance(witness.transform.position, positions.Get(CourtroomPositionId.WitnessStand).position), .1f);
            Object.Destroy(root); Object.Destroy(witness.gameObject);
        }

        [UnityTest]
        public IEnumerator EvidenceEventMakesOnlyThePresentationPropVisible()
        {
            var root = new GameObject("Evidence test root");
            var positions = root.AddComponent<CourtroomPositions>(); positions.Create(CourtroomPositionId.EvidencePresentation, Vector3.zero);
            var controller = root.AddComponent<EvidencePresentationController>(); controller.Initialize(new CourtroomSimulation(new NoopBackend()), positions);
            Assert.IsFalse(controller.IsVisible);
            controller.Present(new CourtroomEvent(CourtroomEventType.EvidencePresented, CourtroomCharacterIds.Defence, "Exhibit D-1", CourtroomCameraTarget.Evidence));
            Assert.IsTrue(controller.IsVisible);
            Object.Destroy(root);
            yield return null;
        }

        private static CourtroomCharacterController CreateCharacter(string name, string id)
        {
            var character = new GameObject(name).AddComponent<CourtroomCharacterController>();
            character.Initialize(id);
            return character;
        }

        private sealed class NoopBackend : ICourtroomBackend
        {
            public string CaseId => "test";
            public string UserSide => "appellant";
            public IEnumerator LoadCase(System.Action<CaseSummary> success, System.Action<string> failure) { yield break; }
            public IEnumerator Respond(RespondRequest body, System.Action<AgentReply> success, System.Action<string> failure) { yield break; }
        }
    }
}
