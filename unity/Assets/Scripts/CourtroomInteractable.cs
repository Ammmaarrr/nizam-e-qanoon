using System;
using UnityEngine;

namespace NizamEQanoon.Unity
{
    public interface IInteractable
    {
        string InteractionId { get; }
        void Interact();
    }

    // Reusable physical interaction bridge; the callback submits a backend-owned action.
    public sealed class CourtroomInteractable : MonoBehaviour, IInteractable
    {
        private Action onInteract;
        private Renderer targetRenderer;
        private Color originalColor;
        public string InteractionId { get; private set; }

        public void Initialize(string id, Action callback)
        {
            InteractionId = id; onInteract = callback; targetRenderer = GetComponent<Renderer>();
            if (targetRenderer != null) originalColor = targetRenderer.material.color;
        }

        public void Interact() { onInteract?.Invoke(); }
        /// <summary>Whether someone is speaking in court: a click on the room then hurries them (D-410) and must not also do this.</summary>
        public static Func<bool> Speaking;
        private void OnMouseDown() { if (!CourtroomTouch.On && !CourtroomTouch.MouseOverControl && Speaking?.Invoke() != true) Interact(); }
        private void OnMouseUpAsButton() { if (CourtroomTouch.On && CourtroomTouch.PressedCourt && Speaking?.Invoke() != true) Interact(); }
        private void OnMouseEnter() { if (targetRenderer != null) targetRenderer.material.color = Color.Lerp(originalColor, Color.white, .08f); }
        private void OnMouseExit() { if (targetRenderer != null) targetRenderer.material.color = originalColor; }
    }
}
