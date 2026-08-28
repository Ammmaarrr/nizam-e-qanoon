using System.Collections.Generic;
using UnityEngine;

namespace NizamEQanoon.Unity
{
    public sealed class CourtroomAnimationController : MonoBehaviour
    {
        private readonly Dictionary<string, CourtroomCharacterController> characters = new Dictionary<string, CourtroomCharacterController>();

        public void Initialize(IEnumerable<CourtroomCharacterController> values)
        {
            foreach (var character in values) characters[character.CharacterId] = character;
        }

        public void Play(string characterId, CourtroomAnimationAction action)
        {
            if (characters.TryGetValue(characterId, out var character)) character.Play(action);
        }

        public void Move(string characterId, CourtroomPositionId destination, CourtroomAnimationAction arrival = CourtroomAnimationAction.Idle)
        {
            if (characters.TryGetValue(characterId, out var character)) character.MoveTo(destination, arrival);
        }
    }
}
