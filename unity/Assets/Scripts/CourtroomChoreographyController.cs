using System.Collections;
using System.Collections.Generic;
using UnityEngine;

namespace NizamEQanoon.Unity
{
    public sealed class CourtroomChoreographyController : MonoBehaviour
    {
        private readonly List<CourtroomCharacterController> actors = new List<CourtroomCharacterController>();
        private readonly List<Vector3> destinations = new List<Vector3>();
        private readonly List<CourtroomAnimationAction> arrivals = new List<CourtroomAnimationAction>();
        private readonly List<Vector3?> facings = new List<Vector3?>();
        private readonly List<bool> exactPlacements = new List<bool>();
        public bool IsRunning { get; private set; }
        public void Register(CourtroomCharacterController actor, Vector3 destination, CourtroomAnimationAction arrival = CourtroomAnimationAction.Sit, Vector3? faceTowards = null, bool exact = false)
        {
            if (actor == null) return;
            actors.Add(actor); destinations.Add(destination); arrivals.Add(arrival); facings.Add(faceTowards); exactPlacements.Add(exact);
        }
        public IEnumerator StageCourt()
        {
            IsRunning = true;
            for (var index = 0; index < actors.Count; index++) { actors[index].MoveToWorld(destinations[index], arrivals[index]); yield return new WaitForSeconds(.2f); }
            var deadline = Time.realtimeSinceStartup + 12f;
            while (actors.Exists(actor => actor != null && actor.IsMoving) && Time.realtimeSinceStartup < deadline) yield return null;
            for (var index = 0; index < actors.Count; index++)
            {
                var actor = actors[index];
                if (actor == null || (actor.IsMoving && actor.CompleteIfAt(destinations[index], arrivals[index]))) continue;
                var offMark = new Vector2(actor.transform.position.x - destinations[index].x, actor.transform.position.z - destinations[index].z).sqrMagnitude > .09f;
                if (actor.IsMoving) actor.CancelMovement();
                if (!offMark) continue;
                // On a slow device (the phone) the walk can run out of time, or never start, and counsel were left
                // standing in the gallery aisle. Put the actor on its mark, facing the bench unless a facing is set below.
                actor.PlaceAt(destinations[index]);
                actor.FaceTowards(destinations[index] + Vector3.forward * 5f);
                actor.Play(arrivals[index]);
            }
            for (var index = 0; index < actors.Count; index++)
                if (actors[index] != null && (facings[index].HasValue || exactPlacements[index]))
                {
                    actors[index].SettleAt(destinations[index], facings[index], exactPlacements[index]);
                    if (exactPlacements[index]) actors[index].Play(arrivals[index]); // a cancelled walk never played its arrival pose
                }
            foreach (var actor in actors)
            {
                if (actor == null || !actor.CharacterId.StartsWith("supporting_")) continue;
                actor.SetNavigationEnabled(false);
                if (actor.CharacterId.StartsWith("supporting_Gallery_spectator")) actor.transform.rotation = Quaternion.identity;
            }
            IsRunning = false;
        }
        public IEnumerator ClearCourt(Vector3 exit)
        {
            IsRunning = true;
            foreach (var actor in actors) if (actor != null) { actor.SetNavigationEnabled(true); actor.MoveToWorld(exit); }
            var deadline = Time.realtimeSinceStartup + 12f;
            while (actors.Exists(actor => actor != null && actor.IsMoving) && Time.realtimeSinceStartup < deadline) yield return null;
            foreach (var actor in actors) if (actor != null && actor.IsMoving) actor.CancelMovement();
            IsRunning = false;
        }
    }
}
