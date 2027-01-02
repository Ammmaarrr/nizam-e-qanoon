using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;

namespace NizamEQanoon.Unity
{
    // The small things a working court has on its tables (D-430): water, tea, pens, loose sheets, law reports taken down and left
    // open, bundles waiting on the counters - and the dust that hangs in the sun. Sheets, pens and dust are drawn as instances.
    public sealed class CourtroomProps : MonoBehaviour
    {
        private struct Batch { public Mesh Mesh; public Material Material; public Matrix4x4[] Places; public bool Shadows; }
        private readonly List<Batch> batches = new List<Batch>(); private Mesh speck; private Material dust; private Matrix4x4[] motes; private int drawnMotes;
        private readonly List<Renderer> refractive = new List<Renderer>(), vapour = new List<Renderer>();
        private static Material water, glass, steam;
        private const string Shaders = "Art/Environment/Shaders/";

        public static CourtroomProps Build() => new GameObject("Courtroom Props").AddComponent<CourtroomProps>();

        private void Awake()
        {
            water = Make("CourtroomWater"); glass = Make("CourtroomGlass"); steam = Make("CourtroomSteam"); dust = Make("CourtroomMotes");
            if (dust != null) dust.enableInstancing = CourtroomQuality.ManyAtOnce;
            var random = new System.Random(247);
            Tables(random); Dust(random); Detail(); CourtroomQuality.Changed += Detail;
        }
        private void OnDestroy() => CourtroomQuality.Changed -= Detail;
        private static Material Make(string name) { var shader = Resources.Load<Shader>(Shaders + name); return shader != null && shader.isSupported ? new Material(shader) { name = name } : null; }

        private void Detail()
        {
            var level = CourtroomQuality.Level;
            foreach (var item in refractive) if (item != null) item.enabled = level > 0;
            foreach (var item in vapour) if (item != null) item.enabled = level > 0;
            drawnMotes = level == 0 || !CourtroomQuality.ManyAtOnce ? 0 : level == 1 ? 350 : 1000;
        }

        private void Tables(System.Random random)
        {
            float Range(float low, float high) => low + (float)random.NextDouble() * (high - low);
            var sheets = new List<Matrix4x4>(); var pens = new List<Matrix4x4>();
            bool On(float x, float z, out Vector3 top) => CourtroomSetDressing.Rest(x, z, out top);
            void Sheets(float x, float z, int count, float spread, float yaw)
            {
                for (var i = 0; i < count; i++) if (On(x + Range(-spread, spread), z + Range(-spread * .6f, spread * .6f), out var top))
                    sheets.Add(Matrix4x4.TRS(top + Vector3.up * (.0012f + i * .0011f), Quaternion.Euler(0f, yaw + Range(-16f, 16f), 0f), new Vector3(1f, Range(.4f, 1.6f), 1f)));
            }
            void Pen(float x, float z) { if (On(x, z, out var top)) pens.Add(Matrix4x4.TRS(top + Vector3.up * .0055f, Quaternion.Euler(90f, Range(0f, 360f), 0f), new Vector3(.0085f, .068f, .0085f))); }
            Sheets(2.75f, -.62f, 4, .10f, 6f); Sheets(3.05f, -.78f, 3, .07f, -8f); Sheets(-2.0f, -.72f, 3, .08f, 10f); Sheets(-3.0f, -.66f, 4, .10f, -5f);
            Sheets(-.55f, 4.85f, 2, .05f, 178f); Sheets(1.95f, 4.95f, 3, .07f, 170f); Sheets(-2.0f, 4.95f, 3, .06f, 186f); Sheets(-2.93f, 1.98f, 3, .05f, 180f);
            Pen(2.98f, -.78f); Pen(1.78f, -.80f); Pen(-2.2f, -.84f); Pen(-2.86f, -.78f); Pen(.55f, 4.78f); Pen(-2.78f, 1.86f);
            Water(3.42f, -.92f); Water(-1.62f, -.95f); Water(1.05f, 4.72f); Water(-3.6f, 1.86f);
            Water(3.27f, 1.98f, 1.605f);  // the witness is given water
            Jug(1.28f, 4.78f); Jug(3.72f, -.98f);
            Tea(-2.62f, 2.22f, true); Tea(-3.72f, -.86f, true); Tea(1.42f, 5.12f, true); Tea(2.05f, -.98f, false);
            OpenBook(1.5f, -.84f, 8f, 3); OpenBook(-2.55f, -.92f, -6f, 4); OpenBook(-1.0f, 5.05f, 184f, 5);
            batches.Add(new Batch { Mesh = SheetMesh(), Material = Paint(new Color(.80f, .77f, .69f), .10f, "Loose Paper"), Places = sheets.ToArray(), Shadows = false });
            batches.Add(new Batch { Mesh = PenMesh(), Material = Paint(new Color(.05f, .07f, .16f), .62f, "Pen"), Places = pens.ToArray(), Shadows = true });
        }

        private static Material Paint(Color color, float gloss, string name, float metallic = 0f)
        {
            var shader = CourtroomSurfaces.Shader; var material = new Material(shader != null && shader.isSupported ? shader : Shader.Find("Standard")) { name = name, color = color, enableInstancing = CourtroomQuality.ManyAtOnce };
            material.SetFloat("_Glossiness", gloss); material.SetFloat("_Metallic", metallic); if (material.HasProperty("_Vary")) { material.SetFloat("_Vary", .05f); material.SetFloat("_Dust", 0f); material.SetFloat("_Micro", .03f); }
            return material;
        }

        private GameObject Part(string name, Mesh mesh, Material material, Vector3 place, Transform parent, bool shadow)
        {
            var item = new GameObject(name, typeof(MeshFilter), typeof(MeshRenderer)); item.transform.SetParent(parent, false); item.transform.localPosition = place;
            item.GetComponent<MeshFilter>().sharedMesh = mesh; var part = item.GetComponent<MeshRenderer>(); part.sharedMaterial = material; part.shadowCastingMode = shadow ? ShadowCastingMode.On : ShadowCastingMode.Off;
            return item;
        }
        private Transform At(string name, float x, float z, float height)
        {
            var top = new Vector3(x, height, z); if (height <= 0f && !CourtroomSetDressing.Rest(x, z, out top)) return null;
            var root = new GameObject(name).transform; root.SetParent(transform, false); root.position = top; return root;
        }

        private static Mesh tumblerMesh, tumblerWater, jugMesh, jugWater, cupMesh, saucerMesh, teaMesh, coverMesh;
        private void Water(float x, float z, float height = 0f)
        {
            if (glass == null || water == null) return; var root = At("Water Glass", x, z, height); if (root == null) return;
            tumblerMesh ??= Lathe("Tumbler", 28, new Vector2(0f, .001f), new Vector2(.029f, .001f), new Vector2(.031f, .004f), new Vector2(.036f, .112f), new Vector2(.0352f, .1135f), new Vector2(.0344f, .112f), new Vector2(.0295f, .012f), new Vector2(0f, .010f));
            tumblerWater ??= Lathe("Tumbler water", 28, new Vector2(0f, .0125f), new Vector2(.0288f, .0125f), new Vector2(.0325f, .083f), new Vector2(.0318f, .0842f), new Vector2(0f, .0836f));
            refractive.Add(Part("Water", tumblerWater, water, Vector3.zero, root, false).GetComponent<Renderer>()); Part("Tumbler", tumblerMesh, glass, Vector3.zero, root, false);
        }
        private void Jug(float x, float z)
        {
            if (glass == null || water == null) return; var root = At("Water Jug", x, z, 0f); if (root == null) return;
            jugMesh ??= Lathe("Jug", 32, new Vector2(0f, .001f), new Vector2(.050f, .001f), new Vector2(.055f, .008f), new Vector2(.064f, .07f), new Vector2(.058f, .15f), new Vector2(.044f, .195f), new Vector2(.050f, .228f), new Vector2(.048f, .228f), new Vector2(.042f, .195f), new Vector2(.056f, .15f), new Vector2(.062f, .07f), new Vector2(.053f, .012f), new Vector2(0f, .010f));
            jugWater ??= Lathe("Jug water", 32, new Vector2(0f, .0125f), new Vector2(.0525f, .0125f), new Vector2(.0612f, .07f), new Vector2(.0572f, .135f), new Vector2(.0562f, .1362f), new Vector2(0f, .1356f));
            coverMesh ??= Lathe("Jug cover", 32, new Vector2(0f, .262f), new Vector2(.006f, .262f), new Vector2(.006f, .243f), new Vector2(.030f, .238f), new Vector2(.052f, .229f), new Vector2(.052f, .226f), new Vector2(0f, .226f));
            refractive.Add(Part("Water", jugWater, water, Vector3.zero, root, false).GetComponent<Renderer>()); Part("Jug", jugMesh, glass, Vector3.zero, root, false);
            Part("Cover", coverMesh, Paint(new Color(.80f, .79f, .76f), .72f, "Steel cover", .9f), Vector3.zero, root, true);
        }
        private void Tea(float x, float z, bool hot)
        {
            var root = At("Tea Cup", x, z, 0f); if (root == null) return; var china = Paint(new Color(.90f, .88f, .83f), .74f, "China");
            saucerMesh ??= Lathe("Saucer", 36, new Vector2(0f, .003f), new Vector2(.034f, .002f), new Vector2(.052f, .007f), new Vector2(.072f, .015f), new Vector2(.0725f, .0168f), new Vector2(.052f, .0095f), new Vector2(.034f, .005f), new Vector2(0f, .005f));
            cupMesh ??= Lathe("Cup", 36, new Vector2(0f, .006f), new Vector2(.021f, .006f), new Vector2(.023f, .011f), new Vector2(.033f, .028f), new Vector2(.039f, .052f), new Vector2(.041f, .067f), new Vector2(.0398f, .068f), new Vector2(.0375f, .052f), new Vector2(.031f, .029f), new Vector2(.019f, .013f), new Vector2(0f, .012f));
            teaMesh ??= Lathe("Tea", 36, new Vector2(.0382f, .057f), new Vector2(0f, .057f));
            Part("Saucer", saucerMesh, china, Vector3.zero, root, true); Part("Cup", cupMesh, china, Vector3.zero, root, true); Part("Tea", teaMesh, Paint(new Color(.44f, .24f, .12f), .86f, "Doodh patti"), Vector3.zero, root, false);
            var handle = new GameObject("Handle").transform; handle.SetParent(root, false); handle.localRotation = Quaternion.Euler(0f, x * 97f % 360f, 0f); Part("Handle", Ring(.0135f, .0032f), china, new Vector3(.046f, .038f, 0f), handle, true);
            if (!hot || steam == null) return;
            var cloud = GameObject.CreatePrimitive(PrimitiveType.Cube); cloud.name = "Steam"; Destroy(cloud.GetComponent<Collider>()); cloud.transform.SetParent(root, false); cloud.transform.localPosition = new Vector3(0f, .185f, 0f); cloud.transform.localScale = new Vector3(.16f, .26f, .16f);
            var part = cloud.GetComponent<Renderer>(); part.sharedMaterial = steam; part.shadowCastingMode = ShadowCastingMode.Off; part.receiveShadows = false; vapour.Add(part);
        }

        private void OpenBook(float x, float z, float yaw, int seed)
        {
            // A law report left open: two leaves of pages falling away from the spine, over a cloth board.
            var root = At("Open Law Report", x, z, 0f); if (root == null) return; root.rotation = Quaternion.Euler(0f, yaw, 0f);
            var covers = new[] { new Color(.07f, .20f, .12f), new Color(.34f, .06f, .07f), new Color(.07f, .10f, .22f) };
            Part("Pages", BookMesh(), Paint(new Color(.90f, .86f, .75f), .10f, "Book Paper"), Vector3.zero, root, true);
            var board = GameObject.CreatePrimitive(PrimitiveType.Cube); board.name = "Boards"; Destroy(board.GetComponent<Collider>()); board.transform.SetParent(root, false); board.transform.localPosition = new Vector3(0f, .002f, 0f); board.transform.localScale = new Vector3(.352f, .004f, .256f);
            board.GetComponent<Renderer>().sharedMaterial = Paint(covers[seed % covers.Length], .25f, "Book Cloth");
        }

        private void Dust(System.Random random)
        {
            if (dust == null) return; speck = new Mesh { name = "Mote", vertices = new[] { new Vector3(-.5f, -.5f), new Vector3(.5f, -.5f), new Vector3(.5f, .5f), new Vector3(-.5f, .5f) }, normals = new[] { Vector3.back, Vector3.back, Vector3.back, Vector3.back }, uv = new Vector2[4], triangles = new[] { 0, 1, 2, 0, 2, 3 } }; speck.bounds = new Bounds(Vector3.zero, Vector3.one * 40f);
            motes = new Matrix4x4[1000];
            for (var i = 0; i < motes.Length; i++) motes[i] = Matrix4x4.TRS(new Vector3(-5f + 15f * (float)random.NextDouble(), .3f + 6f * (float)random.NextDouble(), -9f + 15f * (float)random.NextDouble()), Quaternion.identity, Vector3.one * (.004f + .006f * (float)random.NextDouble()));
        }

        /// <summary>The same things as one shape, made once and left in the room.</summary>
        private void Together(Batch batch)
        {
            if (!joined.Add(batch)) return;
            var mesh = new Mesh { name = batch.Material.name + " together", indexFormat = IndexFormat.UInt32 };
            mesh.CombineMeshes(System.Array.ConvertAll(batch.Places, place => new CombineInstance { mesh = batch.Mesh, transform = place }), true, true);
            Part(mesh.name, mesh, batch.Material, transform.InverseTransformPoint(Vector3.zero), transform, batch.Shadows);
        }
        private readonly HashSet<Batch> joined = new HashSet<Batch>();

        private void Update()
        {
            if (Camera.main == null) return;
            foreach (var batch in batches)
            {
                if (batch.Places.Length == 0) continue;
                if (!CourtroomQuality.ManyAtOnce) { Together(batch); continue; }
                var how = new RenderParams(batch.Material) { shadowCastingMode = batch.Shadows ? ShadowCastingMode.On : ShadowCastingMode.Off, receiveShadows = true, reflectionProbeUsage = ReflectionProbeUsage.BlendProbes };
                Graphics.RenderMeshInstanced(how, batch.Mesh, 0, batch.Places);
            }
            if (motes != null && drawnMotes > 0) Graphics.RenderMeshInstanced(new RenderParams(dust) { worldBounds = new Bounds(new Vector3(2f, 3f, -2f), new Vector3(20f, 12f, 24f)) }, speck, 0, motes, drawnMotes);
        }

        // ---- shapes ---------------------------------------------------------------------------------------------------

        /// <summary>A shape turned about its upright axis from a profile (radius, height), smooth round and creased along where the profile turns sharply.</summary>
        private static Mesh Lathe(string name, int around, params Vector2[] profile)
        {
            var vertices = new List<Vector3>(); var normals = new List<Vector3>(); var triangles = new List<int>();
            for (var p = 0; p < profile.Length - 1; p++)
            {
                Vector2 a = profile[p], b = profile[p + 1], along = (b - a).normalized; var flat = new Vector2(along.y, -along.x);
                Vector2 Join(int from, int to) { if (from < 0 || to >= profile.Length) return flat; var other = (profile[to] - profile[from]).normalized; var turned = new Vector2(other.y, -other.x); return Vector2.Dot(turned, flat) > .6f ? (turned + flat).normalized : flat; }
                Vector2 na = Join(p - 1, p), nb = Join(p + 1, p + 2); var start = vertices.Count;
                for (var i = 0; i <= around; i++)
                {
                    var angle = i * Mathf.PI * 2f / around; float c = Mathf.Cos(angle), s = Mathf.Sin(angle);
                    vertices.Add(new Vector3(a.x * c, a.y, a.x * s)); normals.Add(new Vector3(na.x * c, na.y, na.x * s)); vertices.Add(new Vector3(b.x * c, b.y, b.x * s)); normals.Add(new Vector3(nb.x * c, nb.y, nb.x * s));
                }
                for (var i = 0; i < around; i++) { var s = start + i * 2; triangles.AddRange(new[] { s, s + 1, s + 3, s, s + 3, s + 2 }); }
            }
            var mesh = new Mesh { name = name }; mesh.SetVertices(vertices); mesh.SetNormals(normals); mesh.SetUVs(0, new Vector2[vertices.Count]); mesh.SetTriangles(triangles, 0); Tangents(mesh); mesh.RecalculateBounds(); return mesh;
        }
        private static void Tangents(Mesh mesh)
        {
            var normals = mesh.normals; var tangents = new Vector4[normals.Length];
            for (var i = 0; i < normals.Length; i++) { var side = Vector3.Cross(Mathf.Abs(normals[i].y) < .9f ? Vector3.up : Vector3.right, normals[i]).normalized; tangents[i] = new Vector4(side.x, side.y, side.z, 1f); }
            mesh.tangents = tangents;
        }
        private static Mesh Ring(float radius, float thick)
        {
            const int around = 20, tube = 8; var vertices = new List<Vector3>(); var normals = new List<Vector3>(); var triangles = new List<int>();
            for (var i = 0; i <= around; i++) for (var j = 0; j <= tube; j++)
            {
                float a = i * Mathf.PI * 2f / around, b = j * Mathf.PI * 2f / tube; var out1 = new Vector3(Mathf.Cos(a), Mathf.Sin(a), 0f); var normal = out1 * Mathf.Cos(b) + Vector3.forward * Mathf.Sin(b); vertices.Add(out1 * radius + normal * thick); normals.Add(normal);
                if (i < around && j < tube) { var s = i * (tube + 1) + j; triangles.AddRange(new[] { s, s + tube + 1, s + 1, s + 1, s + tube + 1, s + tube + 2 }); }
            }
            var mesh = new Mesh { name = "Cup handle" }; mesh.SetVertices(vertices); mesh.SetNormals(normals); mesh.SetUVs(0, new Vector2[vertices.Count]); mesh.SetTriangles(triangles, 0); Tangents(mesh); mesh.RecalculateBounds(); return mesh;
        }
        private static Mesh PenMesh() => Lathe("Pen", 10, new Vector2(0f, -1f), new Vector2(.12f, -.98f), new Vector2(.5f, -.78f), new Vector2(.5f, .96f), new Vector2(.40f, 1f), new Vector2(0f, 1f));
        // A foolscap sheet that does not lie quite flat.
        private static Mesh SheetMesh()
        {
            const int n = 6; var vertices = new Vector3[(n + 1) * (n + 1)]; var triangles = new int[n * n * 6];
            for (var y = 0; y <= n; y++) for (var x = 0; x <= n; x++) { float u = x / (float)n - .5f, v = y / (float)n - .5f; vertices[y * (n + 1) + x] = new Vector3(u * .21f, .0035f * Mathf.Pow(Mathf.Abs(u + v), 3f) * 6f, v * .33f); }
            for (int y = 0, t = 0; y < n; y++) for (var x = 0; x < n; x++) { var s = y * (n + 1) + x; foreach (var k in new[] { s, s + n + 1, s + 1, s + 1, s + n + 1, s + n + 2 }) triangles[t++] = k; }
            var mesh = new Mesh { name = "Loose sheet", vertices = vertices, uv = new Vector2[vertices.Length], triangles = triangles }; mesh.RecalculateNormals(); Tangents(mesh); mesh.RecalculateBounds(); return mesh;
        }
        private static Mesh bookMesh;
        private static Mesh BookMesh()
        {
            if (bookMesh != null) return bookMesh; const int n = 14; var vertices = new List<Vector3>(); var triangles = new List<int>();
            float Rise(float u) { var a = Mathf.Abs(u); return .005f + .022f * Mathf.Sin(Mathf.Clamp01(a * 1.15f) * Mathf.PI) * (1f - a * .35f) + .008f * (1f - a) * (a > .03f ? 1f : a / .03f); }
            for (var i = 0; i <= n; i++) { var u = -1f + 2f * i / n; var x = u * .168f; foreach (var z in new[] { -.12f, .12f }) { vertices.Add(new Vector3(x, Rise(u), z)); } }
            for (var i = 0; i < n; i++) { var s = i * 2; triangles.AddRange(new[] { s, s + 1, s + 3, s, s + 3, s + 2 }); }
            foreach (var z in new[] { -.12f, .12f }) { var s = vertices.Count; for (var i = 0; i <= n; i++) { var u = -1f + 2f * i / n; vertices.Add(new Vector3(u * .168f, Rise(u), z)); vertices.Add(new Vector3(u * .168f, .004f, z)); } for (var i = 0; i < n; i++) { var k = s + i * 2; triangles.AddRange(z < 0f ? new[] { k, k + 2, k + 1, k + 1, k + 2, k + 3 } : new[] { k, k + 1, k + 2, k + 1, k + 3, k + 2 }); } }
            foreach (var x in new[] { -.168f, .168f }) { var s = vertices.Count; vertices.AddRange(new[] { new Vector3(x, .004f, -.12f), new Vector3(x, Rise(1f), -.12f), new Vector3(x, Rise(1f), .12f), new Vector3(x, .004f, .12f) }); triangles.AddRange(x > 0f ? new[] { s, s + 1, s + 2, s, s + 2, s + 3 } : new[] { s, s + 2, s + 1, s, s + 3, s + 2 }); }
            bookMesh = new Mesh { name = "Open book" }; bookMesh.SetVertices(vertices); bookMesh.SetUVs(0, new Vector2[vertices.Count]); bookMesh.SetTriangles(triangles, 0); bookMesh.RecalculateNormals(); Tangents(bookMesh); bookMesh.RecalculateBounds(); return bookMesh;
        }
    }
}
