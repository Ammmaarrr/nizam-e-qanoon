using System.Collections.Generic;
using UnityEngine;

namespace NizamEQanoon.Unity
{
    public sealed class CourtroomAnimationController : MonoBehaviour
    {
        private readonly Dictionary<string, CourtroomCharacterController> characters = new Dictionary<string, CourtroomCharacterController>();

        public void Initialize(IEnumerable<CourtroomCharacterController> values)
        {
            // A controller whose Initialize(...) was never called (e.g. a stray prefab instance)
            // has a null CharacterId; Dictionary.set_Item throws ArgumentNullException on a null
            // key, which would otherwise abort CourtroomBootstrap.Start() for every character.
            foreach (var character in values)
            {
                if (string.IsNullOrEmpty(character.CharacterId)) { Debug.LogWarning($"Skipping uninitialized CourtroomCharacterController on '{character.gameObject.name}'.", character); continue; }
                characters[character.CharacterId] = character;
            }
        }

        public void Play(string characterId, CourtroomAnimationAction action)
        {
            if (characters.TryGetValue(characterId, out var character)) character.Play(action);
        }

        // Has one character look at another (null target: look ahead again). Only the judge is given a head look, and only
        // where the rig is humanoid; the turn itself is small and slow (CourtroomHeadLook).
        public void Attend(string characterId, string targetId)
        {
            if (!characters.TryGetValue(characterId, out var character)) return;
            var animator = character.GetComponent<Animator>();
            if (animator == null || !animator.isHuman) return;
            var look = character.GetComponent<CourtroomHeadLook>() ?? character.gameObject.AddComponent<CourtroomHeadLook>();
            look.Target = targetId != null && targetId != characterId && characters.TryGetValue(targetId, out var target) ? target.transform : null;
        }

        public void Move(string characterId, CourtroomPositionId destination, CourtroomAnimationAction arrival = CourtroomAnimationAction.Idle)
        {
            if (characters.TryGetValue(characterId, out var character)) character.MoveTo(destination, arrival);
        }

        // Moves a character who is not already at (or walking to) the place; one standing there is left alone.
        public void MoveIfElsewhere(string characterId, CourtroomPositionId destination, CourtroomAnimationAction arrival = CourtroomAnimationAction.Idle)
        {
            if (characters.TryGetValue(characterId, out var character) && (character.CurrentPosition != destination || character.IsMoving)) character.MoveTo(destination, arrival);
        }
    }
}
