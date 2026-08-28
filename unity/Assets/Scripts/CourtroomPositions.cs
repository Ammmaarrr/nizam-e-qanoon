using System.Collections.Generic;
using UnityEngine;

namespace NizamEQanoon.Unity
{
    public sealed class CourtroomPositions : MonoBehaviour
    {
        private readonly Dictionary<CourtroomPositionId, Transform> positions = new Dictionary<CourtroomPositionId, Transform>();

        public Transform Create(CourtroomPositionId id, Vector3 location)
        {
            var marker = new GameObject(id.ToString()).transform;
            marker.SetParent(transform, false);
            marker.position = location;
            positions[id] = marker;
            return marker;
        }

        public Transform Get(CourtroomPositionId id) => positions.TryGetValue(id, out var value) ? value : null;
    }
}
