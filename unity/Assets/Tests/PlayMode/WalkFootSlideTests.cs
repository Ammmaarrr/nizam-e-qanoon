using System.Collections;
using System.Collections.Generic;
using System.Linq;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.TestTools;

namespace NizamEQanoon.Unity.Tests.PlayMode
{
    // Moves each walker at the speed the game moves them, with the walk playing, and measures how fast the planted foot
    // slides over the floor. A planted foot should stay put; the test fails when it moves faster than 0.15 m/s on average.
    public sealed class WalkFootSlideTests
    {
        private const float MaxSlide = .15f;

        [UnityTest]
        public IEnumerator PlantedFeetStayOnTheFloorWhileCharactersWalk()
        {
            LogAssert.ignoreFailingMessages = true; // the bare test scene has no baked NavMesh
            new GameObject("Foot slide test bootstrap").AddComponent<CourtroomBootstrap>();
            yield return null; yield return null;

            var report = new List<string>(); var failures = new List<string>();
            foreach (var role in new[] { CourtroomCharacterRole.DefenceLawyer, CourtroomCharacterRole.Prosecutor, CourtroomCharacterRole.Witness, CourtroomCharacterRole.Accused, CourtroomCharacterRole.Judge })
            {
                var character = Object.FindObjectsByType<CourtroomCharacterController>(FindObjectsSortMode.None).FirstOrDefault(c => c.Role == role && !c.CharacterId.StartsWith("supporting_"));
                Assert.IsNotNull(character, $"no {role} in the scene");
                var animator = character.GetComponent<Animator>();
                Assert.IsTrue(animator != null && animator.isHuman, $"{role} has no humanoid animator");
                var binding = character.GetComponent<CourtroomAnimationBinding>(); var judge = character.GetComponent<JudgeAnimationBinding>();
                float speed;
                if (role == CourtroomCharacterRole.Judge) speed = 3.45f / 4.2f; // the entrance in CourtroomOpeningSequence
                else { Assert.IsNotNull(binding); Assert.Greater(binding.WalkPace, .1f, $"{role} walk pace unknown"); speed = CourtroomCharacterController.TravelSpeedFor(binding.WalkPace); }

                var leftLeg = animator.GetBoneTransform(HumanBodyBones.LeftUpperLeg); var rightLeg = animator.GetBoneTransform(HumanBodyBones.RightUpperLeg);
                var leftFoot = animator.GetBoneTransform(HumanBodyBones.LeftFoot); var rightFoot = animator.GetBoneTransform(HumanBodyBones.RightFoot);
                var direction = CourtroomHeadLook.BodyForward(leftLeg.position, rightLeg.position);
                if (role == CourtroomCharacterRole.Judge) judge.Play(CourtroomAnimationAction.Walk); else binding.SetLocomotion(true);
                yield return null;

                var slides = new List<float>(); var began = Time.time; Vector3? previous = null; int previousFoot = -1;
                while (Time.time - began < 4f)
                {
                    character.transform.position += direction * speed * Time.deltaTime;
                    if (role == CourtroomCharacterRole.Judge) judge.SetWalkPace(speed); else binding.SetLocomotion(1f, speed);
                    yield return new WaitForEndOfFrame();
                    var feet = new[] { leftFoot, rightFoot }; var planted = feet[0].position.y <= feet[1].position.y ? 0 : 1;
                    var position = feet[planted].position; position.y = 0f;
                    if (Time.time - began > 1f && previous.HasValue && planted == previousFoot && Time.deltaTime > 0f)
                        slides.Add(Vector3.Distance(position, previous.Value) / Time.deltaTime);
                    previous = position; previousFoot = planted;
                }
                Assert.Greater(slides.Count, 20, $"{role}: too few planted-foot samples");
                var mean = slides.Average(); slides.Sort(); var median = slides[slides.Count / 2];
                report.Add($"{role}: travel {speed:0.00} m/s, planted foot slides {mean:0.000} m/s on average (median {median:0.000}, {slides.Count} samples)");
                if (mean > MaxSlide) failures.Add(report.Last());
                if (role == CourtroomCharacterRole.Judge) judge.SetWalkPace(0f);
            }
            foreach (var line in report) Debug.Log("Foot slide " + line);
            Assert.IsEmpty(failures, "planted feet slide faster than " + MaxSlide + " m/s:\n" + string.Join("\n", failures));
        }
    }
}
