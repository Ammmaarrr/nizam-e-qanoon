using System.Collections;
using UnityEngine;

namespace NizamEQanoon.Unity
{
    // Placeholder-model component. A rigged asset can replace the visual without changing event IDs or actions.
    public sealed class CourtroomCharacterController : MonoBehaviour
    {
        public string CharacterId { get; private set; }
        public CourtroomCharacterRole Role { get; private set; }
        public CourtroomAnimationAction CurrentAction { get; private set; } = CourtroomAnimationAction.Idle;
        public CourtroomCharacterState State { get; private set; } = CourtroomCharacterState.Waiting;
        public CourtroomPositionId CurrentPosition { get; private set; }
        private Coroutine activeAnimation;
        private Coroutine activeMovement;
        private CourtroomPositions positions;

        public void Initialize(string characterId, CourtroomCharacterRole role, CourtroomPositions positionMap, CourtroomPositionId initialPosition)
        {
            CharacterId = characterId; Role = role; positions = positionMap; CurrentPosition = initialPosition;
            var start = positions.Get(initialPosition); if (start != null) transform.position = start.position;
        }
        public void Initialize(string characterId) => CharacterId = characterId;

        public void Play(CourtroomAnimationAction action)
        {
            CurrentAction = action;
            GetComponent<JudgeAnimationBinding>()?.Play(action);
            GetComponent<CourtroomAnimationBinding>()?.Play(action);
            State = action == CourtroomAnimationAction.Speak || action == CourtroomAnimationAction.Gavel ? CourtroomCharacterState.Speaking
                : action == CourtroomAnimationAction.Sit ? CourtroomCharacterState.Seated
                : action == CourtroomAnimationAction.Stand ? CourtroomCharacterState.Standing : CourtroomCharacterState.Waiting;
            if (activeAnimation != null) StopCoroutine(activeAnimation);
            if (action != CourtroomAnimationAction.Idle) activeAnimation = StartCoroutine(Pulse());
        }

        private IEnumerator Pulse()
        {
            var original = transform.localScale;
            transform.localScale = original * 1.12f;
            yield return new WaitForSeconds(.25f);
            transform.localScale = original;
            CurrentAction = CourtroomAnimationAction.Idle;
            if (State == CourtroomCharacterState.Speaking) State = CourtroomCharacterState.Listening;
        }

        public void MoveTo(CourtroomPositionId destination, CourtroomAnimationAction arrival = CourtroomAnimationAction.Idle)
        {
            if (activeMovement != null) StopCoroutine(activeMovement);
            activeMovement = StartCoroutine(Move(destination, arrival));
        }

        private IEnumerator Move(CourtroomPositionId destination, CourtroomAnimationAction arrival)
        {
            if (positions == null) yield break;
            var target = positions.Get(destination); if (target == null) yield break;
            State = CourtroomCharacterState.Standing;
            yield return null;
            State = CourtroomCharacterState.Walking;
            while ((transform.position - target.position).sqrMagnitude > .01f)
            {
                transform.position = Vector3.MoveTowards(transform.position, target.position, Time.deltaTime * 3f);
                transform.rotation = Quaternion.Slerp(transform.rotation, Quaternion.LookRotation(target.position - transform.position), Time.deltaTime * 8f);
                yield return null;
            }
            CurrentPosition = destination;
            State = CourtroomCharacterState.Waiting;
            if (arrival != CourtroomAnimationAction.Idle) Play(arrival);
        }
    }
}
