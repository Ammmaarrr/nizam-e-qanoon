using System;
using System.Collections.Generic;
using UnityEngine;

namespace NizamEQanoon.Unity
{
    // Gives the room's plain materials the "Courtroom/Surface" shader (D-430): each kind of thing - wood, stone, plaster, cloth,
    // leather, metal, paper - gets its own amount of colour variation, polish variation, relief and dust. People, pictures, the
    // flag and the view outside keep the materials they have.
    public static class CourtroomSurfaces
    {
        private const string MaterialsPath = "Art/Environment/Materials/";
        private static Shader shader; private static Texture2D noise; private static Material plaster;
        private static readonly Dictionary<Material, Material> made = new Dictionary<Material, Material>();

        public static Shader Shader => shader != null ? shader : shader = Resources.Load<Shader>("Art/Environment/Shaders/CourtroomSurface");
        public static Texture2D Noise => noise != null ? noise : noise = MakeNoise(256, 1861);

        public enum Kind { Paint, Wood, Stone, Plaster, Cloth, Leather, Metal, Paper }

        public static void Apply()
        {
            if (Shader == null || !Shader.isSupported) return; // the plain materials stand
            made.Clear(); Shader.SetGlobalTexture("_CourtNoise", Noise); Shade();
            CourtroomLook.Changed -= Shade; CourtroomLook.Changed += Shade;
            foreach (var renderer in UnityEngine.Object.FindObjectsByType<MeshRenderer>(FindObjectsInactive.Include, FindObjectsSortMode.None))
            {
                if (Skip(renderer)) continue;
                var materials = renderer.sharedMaterials; var changed = false;
                for (var index = 0; index < materials.Length; index++)
                {
                    var from = materials[index];
                    if (from == null || from.shader.name != "Standard" && from.shader.name != "Courtroom/DoubleSidedStandard" || from.renderQueue >= 3000) continue;
                    if (!made.TryGetValue(from, out var to)) made[from] = to = Convert(from, KindOf(from, renderer.name));
                    materials[index] = to; changed = true;
                }
                if (changed) renderer.sharedMaterials = materials;
            }
        }

        /// <summary>The furniture that never moves, drawn together: some 800 pieces otherwise cost a call each, and again for every shadow.</summary>
        public static void Batch()
        {
            var still = new List<GameObject>();
            foreach (var renderer in UnityEngine.Object.FindObjectsByType<MeshRenderer>(FindObjectsInactive.Exclude, FindObjectsSortMode.None))
            {
                var filter = renderer.GetComponent<MeshFilter>(); var name = renderer.name;
                if (!renderer.enabled || filter == null || filter.sharedMesh == null || !filter.sharedMesh.isReadable || renderer.sharedMaterial == null || renderer.sharedMaterial.shader != Shader) continue;
                if (name.StartsWith("Side", StringComparison.Ordinal) && name.StartsWith("SideWall_", StringComparison.Ordinal) || renderer.GetComponentInParent<CourtroomFanSpin>() != null || renderer.GetComponentInParent<CourtroomWallClock>() != null || renderer.GetComponentInParent<Animator>() != null || renderer.GetComponentInParent<CourtroomInteractable>() != null) continue;
                still.Add(renderer.gameObject);
            }
            if (still.Count > 1) StaticBatchingUtility.Combine(still.ToArray(), new GameObject("Courtroom static batches"));
        }

        private static void Shade() => Shader.SetGlobalVector("_CourtLook", new Vector4(CourtroomLook.Vary, CourtroomLook.Polish, CourtroomLook.Relief, CourtroomLook.Dust));

        private static bool Skip(Renderer renderer)
        {
            var name = renderer.name;
            return name.StartsWith("Audience", StringComparison.Ordinal) || name.StartsWith("Exterior", StringComparison.Ordinal) || name.StartsWith("Pakistan Flag", StringComparison.Ordinal)
                || name == "Artwork" || name == "Clock Face" || name == "Court Sign Bilingual" || name == "Advocate Gown" || renderer.GetComponentInParent<Animator>() != null;
        }

        public static Kind KindOf(Material material, string part)
        {
            var name = material.name; var map = material.mainTexture != null ? material.mainTexture.name : string.Empty;
            bool Has(string text, params string[] words) { foreach (var word in words) if (text.IndexOf(word, StringComparison.OrdinalIgnoreCase) >= 0) return true; return false; }
            if (Has(name, "Paper", "E6DEC7")) return Kind.Paper;
            if (material.HasProperty("_Metallic") && material.GetFloat("_Metallic") > .4f || Has(name, "Bronze", "Brass")) return Kind.Metal;
            if (Has(name, "Curtain", "Fabric", "Linen", "GalleryPew")) return Kind.Cloth;
            if (Has(part, "Cushion", "Arm Pad", "Leather", "Writing Mat")) return Kind.Leather;
            if (Has(map, "teak") || Has(name, "Teak", "CounselDesk", "JudgeDais")) return Kind.Wood;
            if (Has(map, "marble") || Has(name, "Stone", "Grout", "Graphite")) return Kind.Stone;
            if (Has(name, "Plaster", "Recess", "Acoustic")) return Kind.Plaster;
            if (Has(part, "Pedestal", "Plinth", "Reading Desk", "Frame", "Side", "Top", "Back", "Shelf", "Cabinet", "Clock Rim")) return Kind.Wood;
            return Kind.Paint;
        }

        private static Material Convert(Material from, Kind kind)
        {
            var to = new Material(Shader) { name = from.name, color = from.HasProperty("_Color") ? from.color : Color.white, enableInstancing = CourtroomQuality.ManyAtOnce };
            if (from.HasProperty("_MainTex")) { to.mainTexture = from.mainTexture; to.mainTextureScale = from.mainTextureScale; to.mainTextureOffset = from.mainTextureOffset; }
            if (from.HasProperty("_BumpMap") && from.GetTexture("_BumpMap") != null)
            {
                to.SetTexture("_BumpMap", from.GetTexture("_BumpMap")); to.SetTextureScale("_BumpMap", from.GetTextureScale("_BumpMap")); to.SetFloat("_BumpScale", from.GetFloat("_BumpScale"));
            }
            to.SetFloat("_Glossiness", from.HasProperty("_Glossiness") ? from.GetFloat("_Glossiness") : .3f);
            to.SetFloat("_Metallic", from.HasProperty("_Metallic") ? from.GetFloat("_Metallic") : 0f);
            if (from.HasProperty("_EmissionColor") && (from.IsKeywordEnabled("_EMISSION") || from.name.Contains("Glass")))
            {
                to.SetColor("_EmissionColor", from.GetColor("_EmissionColor")); if (from.HasProperty("_EmissionMap") && from.GetTexture("_EmissionMap") != null) to.SetTexture("_EmissionMap", from.GetTexture("_EmissionMap"));
            }
            to.SetFloat("_Cull", from.shader.name == "Courtroom/DoubleSidedStandard" ? 0f : from.HasProperty("_Cull") ? from.GetFloat("_Cull") : 2f);
            Finish(to, kind);
            return to;
        }

        private static void Finish(Material material, Kind kind)
        {
            void Set(float size, float vary, float rough, float micro, float dust) { material.SetFloat("_Size", size); material.SetFloat("_Vary", vary); material.SetFloat("_RoughVary", rough); material.SetFloat("_Micro", micro); material.SetFloat("_Dust", dust); }
            switch (kind)
            {
                case Kind.Wood:
                    // The tints were chosen for the old gamma-space room, where they read browner than they are.
                    Color.RGBToHSV(material.color, out var hue, out var strength, out var value); material.color = Color.HSVToRGB(Mathf.Lerp(hue, .075f, .45f), strength * .80f, value);
                    Set(.55f, .20f, .30f, .05f, .10f);
                    var rough = Resources.Load<Texture2D>(MaterialsPath + "teak_veneer_rough_1k");
                    if (rough != null && material.mainTexture != null && material.mainTexture.name.Contains("teak")) { material.SetTexture("_RoughMap", rough); material.SetFloat("_RoughPhoto", .55f); }
                    break;
                case Kind.Stone:
                    Set(1.3f, .10f, .28f, .025f, .05f);
                    var stone = Resources.Load<Texture2D>(MaterialsPath + "marble_01_rough_1k");
                    if (stone != null && material.mainTexture != null && material.mainTexture.name.Contains("marble")) { material.SetTexture("_RoughMap", stone); material.SetFloat("_RoughPhoto", .5f); }
                    break;
                case Kind.Plaster: Set(1.1f, .12f, .06f, .16f, 0f); break;
                case Kind.Cloth: Set(.35f, .14f, .05f, .20f, .05f); break;
                case Kind.Leather: Set(.12f, .16f, .26f, .28f, .04f); break;
                case Kind.Metal: Set(.3f, .10f, .34f, .04f, .05f); break;
                case Kind.Paper: Set(.3f, .08f, .04f, .10f, .03f); material.SetFloat("_Leaves", 1f); break;
                default: Set(.5f, .08f, .16f, .05f, .06f); break;
            }
        }

        /// <summary>Painted plaster for the long side walls.</summary>
        public static Material Plaster(Color color)
        {
            if (plaster != null) return plaster;
            if (Shader == null || !Shader.isSupported) { plaster = new Material(UnityEngine.Shader.Find("Standard")) { color = color }; plaster.SetFloat("_Glossiness", .12f); return plaster; }
            plaster = new Material(Shader) { name = "Side wall plaster", color = color }; plaster.SetFloat("_Glossiness", .14f); Finish(plaster, Kind.Plaster);
            return plaster;
        }

        /// <summary>A tiling map of layered gradient-free value noise: height in red, its slopes in green and blue, a slower mottling in alpha.</summary>
        public static Texture2D MakeNoise(int size, int seed)
        {
            var lattice = new float[256]; var random = new System.Random(seed); for (var i = 0; i < 256; i++) lattice[i] = (float)random.NextDouble();
            float Value(int x, int y, int period, int layer) { x = (x % period + period) % period; y = (y % period + period) % period; return lattice[(x * 73 + y * 179 + layer * 61 + (x * y * 7 & 255)) & 255]; }
            float Layer(float x, float y, int period, int layer)
            {
                int ix = Mathf.FloorToInt(x), iy = Mathf.FloorToInt(y); float fx = x - ix, fy = y - iy; fx = fx * fx * fx * (fx * (fx * 6 - 15) + 10); fy = fy * fy * fy * (fy * (fy * 6 - 15) + 10);
                return Mathf.Lerp(Mathf.Lerp(Value(ix, iy, period, layer), Value(ix + 1, iy, period, layer), fx), Mathf.Lerp(Value(ix, iy + 1, period, layer), Value(ix + 1, iy + 1, period, layer), fx), fy);
            }
            float Layers(int px, int py, int start, int count, int seedLayer)
            {
                float sum = 0, weight = .5f, total = 0; var period = start;
                for (var octave = 0; octave < count; octave++, period *= 2, weight *= .55f) { sum += weight * Layer((float)px / size * period, (float)py / size * period, period, seedLayer + octave); total += weight; }
                return sum / total;
            }
            var height = new float[size * size]; var slow = new float[size * size];
            for (var y = 0; y < size; y++) for (var x = 0; x < size; x++) { height[y * size + x] = Layers(x, y, 8, 5, 1); slow[y * size + x] = Layers(x, y, 3, 3, 11); }
            Stretch(height); Stretch(slow);
            var pixels = new Color32[size * size]; byte Byte(float value) => (byte)Mathf.RoundToInt(Mathf.Clamp01(value) * 255f);
            for (var y = 0; y < size; y++) for (var x = 0; x < size; x++)
            {
                float At(int ax, int ay) => height[(ay + size) % size * size + (ax + size) % size];
                pixels[y * size + x] = new Color32(Byte(At(x, y)), Byte(.5f + (At(x + 1, y) - At(x - 1, y)) * 2.4f), Byte(.5f + (At(x, y + 1) - At(x, y - 1)) * 2.4f), Byte(slow[y * size + x]));
            }
            var texture = new Texture2D(size, size, TextureFormat.RGBA32, true, true) { name = "Courtroom noise", wrapMode = TextureWrapMode.Repeat, filterMode = FilterMode.Trilinear, anisoLevel = 4 };
            texture.SetPixels32(pixels); texture.Apply(true, true);
            return texture;
        }
        private static void Stretch(float[] values)
        {
            float low = float.MaxValue, high = float.MinValue; foreach (var value in values) { low = Mathf.Min(low, value); high = Mathf.Max(high, value); }
            for (var i = 0; i < values.Length; i++) values[i] = (values[i] - low) / Mathf.Max(1e-5f, high - low);
        }
    }
}
