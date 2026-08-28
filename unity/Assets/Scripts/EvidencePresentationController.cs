using UnityEngine;

namespace NizamEQanoon.Unity
{
    // Receives already-adjudicated evidence events; it never decides admissibility.
    public sealed class EvidencePresentationController : MonoBehaviour
    {
        private CourtroomSimulation simulation;
        private CourtroomEventDispatcher dispatcher;
        private GameObject evidence;
        public bool IsVisible => evidence != null && evidence.activeSelf;
        public void Initialize(CourtroomSimulation value, CourtroomPositions positions)
        {
            simulation = value; simulation.EventRaised += Present;
            CreateEvidence(positions);
        }
        public void Initialize(CourtroomSimulation value, CourtroomEventDispatcher eventDispatcher, CourtroomPositions positions)
        {
            Initialize(value, positions); dispatcher = eventDispatcher; dispatcher.Dispatched += Present;
        }
        private void CreateEvidence(CourtroomPositions positions)
        {
            evidence = GameObject.CreatePrimitive(PrimitiveType.Cube); evidence.name = "Presented Evidence";
            evidence.transform.position = positions.Get(CourtroomPositionId.EvidencePresentation).position + Vector3.up * .35f;
            evidence.transform.localScale = new Vector3(.6f, .04f, .45f); evidence.GetComponent<Renderer>().material.color = new Color(.85f, .76f, .45f); evidence.SetActive(false);
        }
        private void OnDestroy() { if (simulation != null) simulation.EventRaised -= Present; if (dispatcher != null) dispatcher.Dispatched -= Present; }
        public void Present(CourtroomEvent courtroomEvent) { if (courtroomEvent.type == CourtroomEventType.EvidencePresented) evidence.SetActive(true); }
    }
}
