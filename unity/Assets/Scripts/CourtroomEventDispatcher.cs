using System;
using UnityEngine;

namespace NizamEQanoon.Unity
{
    // Coordinates presentation only; it never interprets legal text or advances simulation state.
    public sealed class CourtroomEventDispatcher : MonoBehaviour
    {
        private CourtroomSimulation simulation;
        private CourtroomAnimationController animationController;
        private CourtroomCameraController cameraController;
        private CourtroomPresentation dialogue;

        public event Action<CourtroomEvent> Dispatched;

        public void Initialize(CourtroomSimulation value, CourtroomAnimationController animations, CourtroomCameraController camera, CourtroomPresentation presentation)
        {
            simulation = value;
            animationController = animations;
            cameraController = camera;
            dialogue = presentation;
            simulation.EventRaised += Dispatch;
        }

        private void OnDestroy() { if (simulation != null) simulation.EventRaised -= Dispatch; }

        public void Dispatch(CourtroomEvent courtroomEvent)
        {
            if (courtroomEvent.type == CourtroomEventType.WitnessCalled)
                animationController.Move(CourtroomCharacterIds.Witness, CourtroomPositionId.WitnessStand, CourtroomAnimationAction.Stand);
            else if (courtroomEvent.type == CourtroomEventType.LawyerSpeak || courtroomEvent.type == CourtroomEventType.StudentSpeak)
                animationController.Move(courtroomEvent.speakerId, courtroomEvent.speakerId == CourtroomCharacterIds.Defence ? CourtroomPositionId.DefenceStanding : CourtroomPositionId.ProsecutorStanding, CourtroomAnimationAction.Speak);
            animationController.Play(courtroomEvent.speakerId, courtroomEvent.animation);
            cameraController.Focus(courtroomEvent.camera);
            dialogue.Present(courtroomEvent);
            Dispatched?.Invoke(courtroomEvent);
        }
    }
}
