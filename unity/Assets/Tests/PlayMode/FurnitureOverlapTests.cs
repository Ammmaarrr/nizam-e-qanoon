using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.TestTools;

namespace NizamEQanoon.Unity.Tests.PlayMode
{
    // Lists furniture pieces whose bounding boxes overlap by more than 1 cm, so a moved or resized piece cannot quietly
    // end up inside the panelling, the wall, a door or another piece. Bounding boxes are axis-aligned, so a rotated piece
    // counts with its enlarged box; deliberate contacts (a piece that is meant to sit in or on another) are in Allowed
    // with the reason. The full report, including every furniture piece's bounds, is written to
    // Library/furniture-report.txt on each run (it is not committed).
    public sealed class FurnitureOverlapTests
    {
        private const float MinimumDepth = .01f;

        // Pairs may be listed in either order. Names are matched exactly.
        private static readonly (string a, string b, string why)[] Allowed =
        {
            ("Remodel Judge Platform", "Remodel Bench Joinery", "the bench's returns stand on the lower step and pass through the platform, which is laid around them"),
        };

        // A piece is a named group of renderers. Two pieces overlap when any renderer of one overlaps any renderer of the other
        // (per-renderer boxes, so a big group does not count its empty corners).
        private sealed class Piece { public string Name; public List<Renderer> Renderers = new List<Renderer>(); public Bounds Bounds; }

        [UnityTest]
        public IEnumerator FurnitureDoesNotOverlapByMoreThanOneCentimetre()
        {
            LogAssert.ignoreFailingMessages = true; // the bare test scene has no baked NavMesh, so the bootstrap logs walkability errors that have nothing to do with furniture
            var existing = new HashSet<GameObject>(UnityEngine.SceneManagement.SceneManager.GetActiveScene().GetRootGameObjects());
            new GameObject("Furniture overlap test bootstrap").AddComponent<CourtroomBootstrap>();
            yield return null;
            yield return null;

            var pieces = Collect();
            var report = new StringBuilder();
            report.AppendLine("Furniture pieces (world bounds: centre / size)");
            foreach (var piece in pieces.OrderBy(p => p.Name, StringComparer.Ordinal))
                report.AppendLine($"  {piece.Name}: {piece.Bounds.center:F3} / {piece.Bounds.size:F3}");
            report.AppendLine();
            report.AppendLine("All renderers (name | parent | centre / size)");
            foreach (var renderer in UnityEngine.Object.FindObjectsByType<Renderer>(FindObjectsInactive.Exclude, FindObjectsSortMode.None).OrderBy(r => r.name, StringComparer.Ordinal))
                report.AppendLine($"  {renderer.name} | {(renderer.transform.parent != null ? renderer.transform.parent.name : "-")} | {renderer.bounds.center:F3} / {renderer.bounds.size:F3}");

            var unexpected = new List<string>();
            report.AppendLine();
            report.AppendLine($"Overlaps deeper than {MinimumDepth * 100f:F0} cm (depth = smallest overlap along x, y or z, worst renderer pair)");
            for (var i = 0; i < pieces.Count; i++)
                for (var j = i + 1; j < pieces.Count; j++)
                {
                    if (!Depth(pieces[i].Bounds, pieces[j].Bounds, out _)) continue;
                    var worst = 0f; string pair = null;
                    foreach (var ra in pieces[i].Renderers)
                        foreach (var rb in pieces[j].Renderers)
                            if (Depth(ra.bounds, rb.bounds, out var d) && d > worst) { worst = d; pair = ra.name + " / " + rb.name; }
                    if (worst <= MinimumDepth) continue;
                    var allowed = Allowed.FirstOrDefault(p => (p.a == pieces[i].Name && p.b == pieces[j].Name) || (p.a == pieces[j].Name && p.b == pieces[i].Name));
                    var line = $"{pieces[i].Name}  x  {pieces[j].Name}: {worst * 100f:F1} cm [{pair}]" + (allowed.why != null ? "  (allowed: " + allowed.why + ")" : string.Empty);
                    report.AppendLine("  " + line);
                    if (allowed.why == null) unexpected.Add(line);
                }

            var path = Path.GetFullPath(Path.Combine(Application.dataPath, "..", "Library", "furniture-report.txt"));
            File.WriteAllText(path, report.ToString());
            foreach (var root in UnityEngine.SceneManagement.SceneManager.GetActiveScene().GetRootGameObjects()) // leave the scene as found for the tests that run after this one
                if (!existing.Contains(root)) UnityEngine.Object.Destroy(root);
            yield return null;
            LogAssert.ignoreFailingMessages = false;
            Assert.IsEmpty(unexpected, "Furniture overlaps (see Library/furniture-report.txt):\n" + string.Join("\n", unexpected));
        }

        private static bool Depth(Bounds a, Bounds b, out float depth)
        {
            var x = Mathf.Min(a.max.x, b.max.x) - Mathf.Max(a.min.x, b.min.x);
            var y = Mathf.Min(a.max.y, b.max.y) - Mathf.Max(a.min.y, b.min.y);
            var z = Mathf.Min(a.max.z, b.max.z) - Mathf.Max(a.min.z, b.min.z);
            depth = x > 0f && y > 0f && z > 0f ? Mathf.Min(x, Mathf.Min(y, z)) : 0f;
            return depth > 0f;
        }

        private static Bounds? Combine(IEnumerable<Renderer> renderers)
        {
            Bounds? total = null;
            foreach (var renderer in renderers)
            {
                if (renderer == null || !renderer.enabled || !renderer.gameObject.activeInHierarchy) continue;
                if (total == null) total = renderer.bounds;
                else { var merged = total.Value; merged.Encapsulate(renderer.bounds); total = merged; }
            }
            return total;
        }

        private static void Add(List<Piece> pieces, string name, params Transform[] roots)
        {
            var piece = new Piece { Name = name };
            foreach (var root in roots)
                piece.Renderers.AddRange(root.GetComponentsInChildren<Renderer>().Where(r => r.enabled && r.gameObject.activeInHierarchy));
            AddPiece(pieces, piece);
        }

        private static void AddPiece(List<Piece> pieces, Piece piece)
        {
            var bounds = Combine(piece.Renderers);
            if (bounds == null) return;
            piece.Bounds = bounds.Value;
            pieces.Add(piece);
        }

        private static List<Piece> Collect()
        {
            var pieces = new List<Piece>();
            foreach (var name in new[] { "Law Report Shelves Left", "Law Report Shelves Right", "Witness Reading Ledge", "Remodel Bench Back Panelling" })
            {
                var found = GameObject.Find(name); if (found != null) Add(pieces, name, found.transform);
            }
            var chairs = GameObject.Find("Remodel Bench Chairs");
            if (chairs != null) foreach (Transform chair in chairs.transform) Add(pieces, chair.name, chair);
            var bench = GameObject.Find("Remodel Judge Bench");
            if (bench != null)
            {
                var joinery = new Piece { Name = "Remodel Bench Joinery" };
                foreach (Transform child in bench.transform)
                {
                    if (child.name.StartsWith("Remodel Dais Step", StringComparison.Ordinal) || child.name == "Remodel Judge Platform") Add(pieces, child.name, child);
                    else joinery.Renderers.AddRange(child.GetComponentsInChildren<Renderer>().Where(r => r.enabled && r.gameObject.activeInHierarchy));
                }
                AddPiece(pieces, joinery);
            }
            // The flag (stand, pole, finial and cloth), the judges' door frames and doors, and the side counters beside the dais,
            // grouped by name so each counts as one piece (left and right apart).
            var all = UnityEngine.Object.FindObjectsByType<Renderer>(FindObjectsInactive.Exclude, FindObjectsSortMode.None);
            void Group(string label, Func<Renderer, bool> match)
            {
                var piece = new Piece { Name = label };
                piece.Renderers.AddRange(all.Where(r => r.enabled && match(r)));
                AddPiece(pieces, piece);
            }
            Group("Pakistan Flag", r => r.name.StartsWith("Pakistan Flag", StringComparison.Ordinal));
            foreach (var side in new[] { "-5.0", "5.0" })
                Group("Judge Door " + side, r => r.name.StartsWith("JudgeDoor", StringComparison.Ordinal) && r.name.Contains("_" + side));
            Group("Judge Side Counter Left", r => r.name.StartsWith("JudgeSideCounter", StringComparison.Ordinal) && r.bounds.center.x < 0f);
            Group("Judge Side Counter Right", r => r.name.StartsWith("JudgeSideCounter", StringComparison.Ordinal) && r.bounds.center.x > 0f);
            var authored = GameObject.Find("Courtroom Modern - Authored");
            if (authored != null)
                foreach (var renderer in authored.GetComponentsInChildren<Renderer>())
                    if (renderer.name.StartsWith("Approved_", StringComparison.Ordinal) && (!renderer.name.Contains("_LOD") || renderer.name.EndsWith("_LOD0", StringComparison.Ordinal))
                        && !renderer.name.StartsWith("Approved_JudgeDais", StringComparison.Ordinal)) // the authored dais is one 9 x 5 x 4 m mesh that the remodel trims; its box says nothing
                    {
                        var piece = new Piece { Name = renderer.name }; piece.Renderers.Add(renderer); AddPiece(pieces, piece);
                    }
            return pieces;
        }
    }
}
