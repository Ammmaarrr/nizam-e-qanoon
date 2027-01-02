using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;

namespace NizamEQanoon.Unity
{
    // How the court is lit (D-430). Late-morning sun comes in through the right-hand windows and really is cut by their frames; the
    // key light is a ceiling lay-light, a large glowing panel that also shows in polished wood and brass; wall lamps are lights and
    // not only shapes. Linear colour: Unity's manual gives it as the space in which light adds and falls off as it does in the world.
    public sealed class CourtroomLighting : MonoBehaviour
    {
        // The six window openings, measured from the authored room: the wall's plane, the height, and each window's centre along the wall.
        public const float WindowPlane = 10.9f, WindowLow = 1.35f, WindowHigh = 9.85f, WindowHalf = 1.56f;
        public static readonly float[] WindowCentres = { -9.92f, -3.34f, 3.24f };
        public static CourtroomLighting Current { get; private set; }
        public Light Sun { get; private set; }

        private readonly List<Light> softbox = new List<Light>(), sky = new List<Light>(), practical = new List<Light>(), rims = new List<Light>(), fills = new List<Light>();
        private readonly Dictionary<Light, float> authored = new Dictionary<Light, float>();
        private readonly List<Material> lampGlass = new List<Material>(); private Material panel, view; private ReflectionProbe probe;

        public static void Build()
        {
            if (Current != null) return;
            Current = new GameObject("Courtroom Lighting").AddComponent<CourtroomLighting>(); Current.Create();
        }

        private void Create()
        {
            RenderSettings.ambientMode = AmbientMode.Trilight; RenderSettings.fog = false;
            Sun = FindFirstObjectByType<Light>() ?? new GameObject("Courtroom Key Light", typeof(Light)).GetComponent<Light>();
            Sun.type = LightType.Directional; Sun.shadows = LightShadows.Soft; Sun.shadowStrength = 1f; Sun.shadowBias = .04f; Sun.shadowNormalBias = .3f; Sun.transform.position = new Vector3(0f, 12f, 0f);
            CreateSunOpenings();
            CreateLayLight();
            // The lay-light as a source: several spots at its corners, so shadows overlap into a soft edge as a large panel's do.
            Softbox("Bench Spot", new Vector3(-1.2f, 9.6f, .8f), new Vector3(0f, 1.8f, 6.0f), 50f, 1f);
            Softbox("Witness Spot", new Vector3(1.6f, 9.6f, -2.4f), new Vector3(2.6f, 1.2f, 1.2f), 62f, .8f);
            Softbox("Bench Spot Right", new Vector3(2.4f, 9.6f, .2f), new Vector3(0f, 1.8f, 5.8f), 50f, .8f);
            Softbox("Well Spot Left", new Vector3(-2.4f, 9.6f, -3.6f), new Vector3(-1.6f, .8f, .6f), 64f, .8f);
            fills.Add(Keep(Spot("Well Spot", new Vector3(0f, 9.6f, -1.2f), new Vector3(0f, 0f, 0f), 96f, 14f, new Color(1f, .96f, .90f)), .55f));
            fills.Add(Keep(Spot("Gallery Spot", new Vector3(0f, 9.6f, -7f), new Vector3(0f, 0f, -8f), 110f, 14f, new Color(1f, .95f, .88f)), .55f));
            fills.Add(Keep(Spot("Bench Front Glow", new Vector3(0f, 3.4f, -1.6f), new Vector3(0f, 1.3f, 4.6f), 50f, 9f, new Color(1f, .93f, .84f)), .45f));
            fills.Add(Keep(Spot("Panelling Rake Left", new Vector3(-5.8f, 6.2f, 2.2f), new Vector3(-.6f, 3.2f, 6.4f), 38f, 10f, new Color(1f, .90f, .78f)), .7f));
            fills.Add(Keep(Spot("Panelling Rake Right", new Vector3(5.8f, 6.2f, 2.2f), new Vector3(.6f, 3.2f, 6.4f), 38f, 10f, new Color(1f, .90f, .78f)), .7f));
            foreach (var side in new[] { -1f, 1f }) foreach (var centre in WindowCentres) // sky light through each window
                sky.Add(Keep(Spot("Window Sky " + side + " " + centre, new Vector3(side * 10.3f, 5.8f, centre), new Vector3(side * 2f, .8f, centre + .6f), 118f, 15f, new Color(.78f, .87f, 1f)), 1f));
            // Sun on the floor is a second lamp: it throws warm light back up under tables and chins.
            fills.Add(Keep(PointLight("Sun Bounce", new Vector3(3.4f, .7f, .2f), 8.5f, new Color(1f, .82f, .60f)), .7f));
            Rim("Judge Rim", new Vector3(0f, 4.5f, 6.35f), new Vector3(0f, 2.55f - CourtroomLayout.JudgeDrop, 5.85f + CourtroomLayout.ChairShiftBack), 34f, 1.1f); // aimed at the lowered judge
            Rim("Witness Rim", new Vector3(5.4f, 3.3f, 2.6f), new Vector3(3.7f, 1.95f, 1.5f), 28f, 1.0f);
            Rim("Defence Rim", new Vector3(-2.2f, 3.6f, 3.4f), new Vector3(-2.55f, 1.55f, .65f), 26f, .8f);
            Rim("Prosecution Rim", new Vector3(2.2f, 3.6f, 3.4f), new Vector3(2.55f, 1.55f, .65f), 26f, .8f);
            Rim("Accused Rim", new Vector3(-3.3f, 3.2f, .2f), new Vector3(-3.3f, 1.0f, -2.4f), 26f, .7f);
            LightLamps();
            CreateProbe();
            Shade(); Detail();
            CourtroomLook.Changed += Shade; CourtroomQuality.Changed += Detail;
        }

        private void OnDestroy() { CourtroomLook.Changed -= Shade; CourtroomQuality.Changed -= Detail; if (Current == this) Current = null; }

        // The solid wall behind the photographs would stop the sun, so it casts no shadow; a wall that is only a shadow, with the
        // window openings left out, stands just outside it. The window frames and curtains then cut the light themselves.
        private static void CreateSunOpenings()
        {
            foreach (var renderer in FindObjectsByType<MeshRenderer>(FindObjectsInactive.Include, FindObjectsSortMode.None))
            {
                var name = renderer.name;
                if (name.StartsWith("SideWall", StringComparison.Ordinal) || name.StartsWith("Exterior", StringComparison.Ordinal) || name.StartsWith("Ceiling", StringComparison.Ordinal) || name.StartsWith("FloorJoint", StringComparison.Ordinal)
                    || name.StartsWith("Graphite", StringComparison.Ordinal) || name.StartsWith("Courtroom Stone Floor", StringComparison.Ordinal) || name == "Floor" || name == "JudgeWall" || name.StartsWith("Acoustic", StringComparison.Ordinal)
                    || name == "Blade" || name == "Motor" || name == "Cap" || name == "Canopy" || name == "Downrod" || name.StartsWith("Notice", StringComparison.Ordinal))
                    renderer.shadowCastingMode = ShadowCastingMode.Off;
            }
            var vertices = new List<Vector3>(); var triangles = new List<int>();
            void Quad(Vector3 a, Vector3 b, Vector3 c, Vector3 d) { var s = vertices.Count; vertices.AddRange(new[] { a, b, c, d }); triangles.AddRange(new[] { s, s + 1, s + 2, s, s + 2, s + 3, s, s + 2, s + 1, s, s + 3, s + 2 }); }
            const float x = 11.15f, back = -18f, front = 11f, roof = 10.35f;
            void Wall(float z0, float z1, float y0, float y1) => Quad(new Vector3(x, y0, z0), new Vector3(x, y1, z0), new Vector3(x, y1, z1), new Vector3(x, y0, z1));
            Wall(back, front, -1f, WindowLow); Wall(back, front, WindowHigh, roof + .5f);
            var from = back; foreach (var centre in WindowCentres) { Wall(from, centre - WindowHalf, WindowLow, WindowHigh); from = centre + WindowHalf; } Wall(from, front, WindowLow, WindowHigh);
            Quad(new Vector3(-12f, roof, back), new Vector3(-12f, roof, front), new Vector3(x + .3f, roof, front), new Vector3(x + .3f, roof, back));
            Quad(new Vector3(-12f, -1f, -15.3f), new Vector3(-12f, roof, -15.3f), new Vector3(x + .3f, roof, -15.3f), new Vector3(x + .3f, -1f, -15.3f));
            var mesh = new Mesh { name = "Sun openings" }; mesh.SetVertices(vertices); mesh.SetTriangles(triangles, 0); mesh.RecalculateNormals(); mesh.RecalculateBounds();
            var shade = new GameObject("Sun Openings (shadow only)", typeof(MeshFilter), typeof(MeshRenderer)); shade.GetComponent<MeshFilter>().sharedMesh = mesh;
            var cast = shade.GetComponent<MeshRenderer>(); cast.sharedMaterial = new Material(Shader.Find("Standard")); cast.shadowCastingMode = ShadowCastingMode.ShadowsOnly; cast.receiveShadows = false;
        }

        private void CreateLayLight()
        {
            var root = new GameObject("Lay Light").transform; const float width = 5.8f, length = 8.4f, y = 9.84f, z = -1.4f; const int across = 4, along = 6;
            // Frosted glass over tubes: brighter along two lines in each pane.
            const int size = 64; var frost = new Texture2D(size, size, TextureFormat.RGBA32, true) { name = "Frosted lay-light glass", wrapMode = TextureWrapMode.Repeat };
            for (var py = 0; py < size; py++) for (var px = 0; px < size; px++) { var tube = Mathf.Pow(.5f + .5f * Mathf.Cos((px / (float)size * 2f - .5f) * Mathf.PI * 2f), 1.5f); var edge = Mathf.Clamp01(Mathf.Min(Mathf.Min(px, size - px), Mathf.Min(py, size - py)) / 9f); var v = (.70f + .30f * tube) * (.72f + .28f * edge); frost.SetPixel(px, py, new Color(v, v, v)); }
            frost.Apply();
            panel = new Material(CourtroomSurfaces.Shader != null ? CourtroomSurfaces.Shader : Shader.Find("Standard")) { name = "Lay-light glass", color = new Color(.5f, .5f, .5f), mainTextureScale = new Vector2(across, along) };
            panel.SetTexture("_EmissionMap", frost); panel.EnableKeyword("_EMISSION"); panel.SetFloat("_Dust", 0f);
            var glass = GameObject.CreatePrimitive(PrimitiveType.Quad); glass.name = "Lay-light Glass"; Destroy(glass.GetComponent<Collider>()); glass.transform.SetParent(root, false);
            glass.transform.SetPositionAndRotation(new Vector3(0f, y, z), Quaternion.Euler(-90f, 0f, 0f)); glass.transform.localScale = new Vector3(width, length, 1f);
            var renderer = glass.GetComponent<Renderer>(); renderer.sharedMaterial = panel; renderer.shadowCastingMode = ShadowCastingMode.Off;
            var bar = CourtroomSurfaces.Plaster(new Color(.80f, .76f, .68f));
            void Bar(Vector3 centre, Vector3 scale) { var item = GameObject.CreatePrimitive(PrimitiveType.Cube); item.name = "Lay-light Bar"; Destroy(item.GetComponent<Collider>()); item.transform.SetParent(root, false); item.transform.position = centre; item.transform.localScale = scale; var part = item.GetComponent<Renderer>(); part.sharedMaterial = bar; part.shadowCastingMode = ShadowCastingMode.Off; }
            for (var i = 0; i <= across; i++) Bar(new Vector3(-width / 2f + width * i / across, y - .05f, z), new Vector3(i % across == 0 ? .16f : .07f, .12f, length + .16f));
            for (var i = 0; i <= along; i++) Bar(new Vector3(0f, y - .05f, z - length / 2f + length * i / along), new Vector3(width + .16f, .12f, i % along == 0 ? .16f : .07f));
        }

        private void LightLamps()
        {
            var seen = new HashSet<Material>();
            foreach (var renderer in FindObjectsByType<MeshRenderer>(FindObjectsInactive.Exclude, FindObjectsSortMode.None))
            {
                if (!renderer.enabled || renderer.sharedMaterial == null || !renderer.sharedMaterial.name.Contains("Warm_Glass")) { if (renderer.name.StartsWith("ExteriorPhotoBackdrop", StringComparison.Ordinal)) view = renderer.sharedMaterial; continue; }
                if (seen.Add(renderer.sharedMaterial)) lampGlass.Add(renderer.sharedMaterial);
                renderer.shadowCastingMode = ShadowCastingMode.Off;
                if (renderer.name.StartsWith("CeilingDownlight", StringComparison.Ordinal)) continue;
                var centre = renderer.bounds.center; var inward = Mathf.Abs(centre.x) > 9f ? new Vector3(-Mathf.Sign(centre.x), 0f, 0f) : new Vector3(0f, 0f, -Mathf.Sign(centre.z));
                practical.Add(Keep(PointLight(renderer.name + " Light", centre + inward * .22f, 3.6f, new Color(1f, .70f, .40f)), 1f));
            }
        }

        private void CreateProbe()
        {
            // One picture of the room, taken once it is furnished and lit, for polished surfaces to reflect.
            probe = new GameObject("Courtroom architectural reflection", typeof(ReflectionProbe)).GetComponent<ReflectionProbe>();
            probe.transform.position = new Vector3(0f, 3.4f, -1.5f); probe.center = new Vector3(0f, 1.6f, -1.8f); probe.size = new Vector3(22f, 10.4f, 26f);
            probe.mode = ReflectionProbeMode.Realtime; probe.refreshMode = ReflectionProbeRefreshMode.ViaScripting; probe.timeSlicingMode = ReflectionProbeTimeSlicingMode.IndividualFaces;
            probe.boxProjection = true; probe.hdr = true; probe.shadowDistance = 0f; probe.nearClipPlane = .1f;
        }

        // The look's numbers onto the lights.
        private void Shade()
        {
            Sun.color = new Color(1f, .90f, .74f); Sun.intensity = CourtroomLook.Sun; Sun.transform.rotation = Quaternion.Euler(CourtroomLook.SunPitch, CourtroomLook.SunYaw, 0f);
            RenderSettings.ambientSkyColor = new Color(.34f, .36f, .40f) * CourtroomLook.Ambient; RenderSettings.ambientEquatorColor = new Color(.30f, .275f, .25f) * CourtroomLook.Ambient; RenderSettings.ambientGroundColor = new Color(.22f, .185f, .15f) * CourtroomLook.Ambient;
            var tint = Sun.color.linear * CourtroomLook.Sun; Shader.SetGlobalVector("_SunTravel", Sun.transform.forward); Shader.SetGlobalVector("_SunRoom", new Vector4(WindowPlane, WindowLow, WindowHigh, WindowHalf));
            Shader.SetGlobalVector("_SunWindows", new Vector4(WindowCentres[0], WindowCentres[1], WindowCentres[2], 0f)); Shader.SetGlobalVector("_SunTint", new Vector4(tint.r, tint.g, tint.b, 1f));
            void Scale(List<Light> lights, float by) { foreach (var light in lights) if (light != null) light.intensity = authored[light] * by; }
            Scale(softbox, CourtroomLook.Softbox); Scale(sky, CourtroomLook.Sky); Scale(practical, CourtroomLook.Lamps); Scale(rims, CourtroomLook.Rims); Scale(fills, CourtroomLook.Fill);
            if (panel != null) panel.SetColor("_EmissionColor", new Color(1f, .97f, .90f) * CourtroomLook.PanelGlow);
            foreach (var glass in lampGlass) if (glass != null) glass.SetColor("_EmissionColor", new Color(1f, .56f, .22f) * CourtroomLook.LampGlow);
            foreach (var renderer in FindObjectsByType<MeshRenderer>(FindObjectsInactive.Exclude, FindObjectsSortMode.None)) if (renderer.name.StartsWith("Exterior", StringComparison.Ordinal)) foreach (var material in renderer.materials) { material.SetColor("_EmissionColor", Color.white * CourtroomLook.Outside); material.color = Color.black; }
            if (probe != null) { probe.intensity = CourtroomLook.Reflections; probe.RenderProbe(); }
        }

        // What each level of scene detail draws with.
        private void Detail()
        {
            var level = CourtroomQuality.Level;
            for (var i = 0; i < softbox.Count; i++) { var drawn = i < (level == 0 ? 1 : level == 1 ? 2 : 4); softbox[i].shadows = drawn ? LightShadows.Soft : LightShadows.None; softbox[i].shadowResolution = level == 2 ? LightShadowResolution.VeryHigh : LightShadowResolution.High; }
            Sun.shadows = level == 0 ? LightShadows.Hard : LightShadows.Soft; Sun.shadowResolution = level == 2 ? LightShadowResolution.VeryHigh : LightShadowResolution.High;
            QualitySettings.shadowCascades = 2; QualitySettings.shadowDistance = 30f;
            if (probe != null) { probe.resolution = level == 0 ? 128 : 256; probe.RenderProbe(); }
        }

        private Light Keep(Light light, float intensity) { light.intensity = intensity; authored[light] = intensity; light.transform.SetParent(transform, true); return light; }
        private static Light Spot(string name, Vector3 position, Vector3 target, float angle, float range, Color color)
        {
            var light = new GameObject(name, typeof(Light)).GetComponent<Light>(); light.type = LightType.Spot; light.transform.SetPositionAndRotation(position, Quaternion.LookRotation(target - position));
            light.spotAngle = angle; light.innerSpotAngle = angle * .5f; light.range = range; light.color = color; light.shadows = LightShadows.None; return light;
        }
        private static Light PointLight(string name, Vector3 position, float range, Color color)
        {
            var light = new GameObject(name, typeof(Light)).GetComponent<Light>(); light.type = LightType.Point; light.transform.position = position; light.range = range; light.color = color; light.shadows = LightShadows.None; return light;
        }
        private void Softbox(string name, Vector3 position, Vector3 target, float angle, float intensity)
        {
            var light = Keep(Spot(name, position, target, angle, 18f, new Color(1f, .96f, .90f)), intensity); light.shadowStrength = .85f; light.shadowBias = .03f; light.shadowNormalBias = .25f; softbox.Add(light);
        }
        private void Rim(string name, Vector3 position, Vector3 target, float angle, float intensity) => rims.Add(Keep(Spot(name, position, target, angle, Vector3.Distance(position, target) + 1.5f, new Color(.92f, .95f, 1f)), intensity));
    }
}
