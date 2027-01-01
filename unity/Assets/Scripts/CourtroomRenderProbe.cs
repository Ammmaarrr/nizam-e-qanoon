using System.Collections.Generic;
using System.Globalization;
using System.IO;
using UnityEngine;

namespace NizamEQanoon.Unity
{
    /// <summary>
    /// Diagnostic switches for the phone image (polish Phase 1, finding C). If the file
    /// <c>nq_render_probe.txt</c> exists in <see cref="Application.persistentDataPath"/> it is read as
    /// <c>key=value</c> lines and changes the camera set-up. With no file, nothing changes.
    /// Keys: j1pos, j1look (x,y,z), facelight (intensity), mobile (0/1), ao (0/1), smaa (0/1), deferred (0/1; 0 = forward), postfx (0/1), near, far (metres).
    /// </summary>
    public static class CourtroomRenderProbe
    {
        const string FileName = "nq_render_probe.txt";
        static Dictionary<string, string> values;

        static Dictionary<string, string> Values
        {
            get
            {
                if (values != null) return values;
                values = new Dictionary<string, string>();
                try
                {
                    var path = Path.Combine(Application.persistentDataPath, FileName);
                    if (!File.Exists(path)) return values;
                    foreach (var line in File.ReadAllLines(path))
                    {
                        var at = line.IndexOf('=');
                        if (at > 0) values[line.Substring(0, at).Trim().ToLowerInvariant()] = line.Substring(at + 1).Trim();
                    }
                    Debug.Log("Render probe active: " + string.Join(", ", values));
                }
                catch (IOException) { }
                catch (System.UnauthorizedAccessException) { }
                return values;
            }
        }

        /// <summary>
        /// Mobile quality path. True on phones (Android), or when the probe file sets <c>mobile=1</c>; <c>mobile=0</c>
        /// forces the desktop look. On the Samsung A07 (1600x720, deferred, no MSAA) 8 mm wood bevels are thinner than a
        /// pixel and break into white dashes along every moulding, so the mobile path builds wood without bevels.
        /// </summary>
        public static bool MobileQuality => TryFlag("mobile", out var forced) ? forced : Application.isMobilePlatform;

        /// <summary>True and the value when the probe file sets <paramref name="key"/> to 0 or 1.</summary>
        public static bool TryFlag(string key, out bool on)
        {
            on = false;
            if (!Values.TryGetValue(key, out var text)) return false;
            on = text == "1";
            return true;
        }

        public static bool TryNumber(string key, out float number)
        {
            number = 0f;
            return Values.TryGetValue(key, out var text) &&
                   float.TryParse(text, NumberStyles.Float, CultureInfo.InvariantCulture, out number);
        }

        /// <summary>A probe value written as <c>x,y,z</c>.</summary>
        public static bool TryVector(string key, out Vector3 vector)
        {
            vector = default;
            if (!Values.TryGetValue(key, out var text)) return false;
            var parts = text.Split(',');
            if (parts.Length != 3) return false;
            return float.TryParse(parts[0], NumberStyles.Float, CultureInfo.InvariantCulture, out vector.x) &&
                   float.TryParse(parts[1], NumberStyles.Float, CultureInfo.InvariantCulture, out vector.y) &&
                   float.TryParse(parts[2], NumberStyles.Float, CultureInfo.InvariantCulture, out vector.z);
        }

        /// <summary>
        /// Switches applied after the set dressing exists: <c>hide</c> (renderer name prefixes separated by |),
        /// <c>shadows</c> (0/1) and <c>lodbias</c>. Colliders are untouched when renderers are hidden.
        /// </summary>
        public static void ApplyToScene()
        {
            if (TryFlag("shadows", out var shadowsOn) && !shadowsOn) QualitySettings.shadows = ShadowQuality.Disable;
            if (TryNumber("lodbias", out var bias)) QualitySettings.lodBias = bias;
            if (!Values.TryGetValue("hide", out var hide)) return;
            var prefixes = hide.Split('|');
            foreach (var renderer in Object.FindObjectsByType<Renderer>(FindObjectsInactive.Exclude, FindObjectsSortMode.None))
                foreach (var prefix in prefixes)
                    if (prefix.Length > 0 && renderer.name.StartsWith(prefix, System.StringComparison.Ordinal)) { renderer.enabled = false; break; }
        }

        /// <summary>Camera-level switches (rendering path, clip planes).</summary>
        public static void ApplyToCamera(Camera camera)
        {
            if (TryFlag("deferred", out var deferred))
                camera.renderingPath = deferred ? RenderingPath.DeferredShading : RenderingPath.Forward;
            if (TryNumber("near", out var near)) camera.nearClipPlane = near;
            if (TryNumber("far", out var far)) camera.farClipPlane = far;
        }
    }
}
