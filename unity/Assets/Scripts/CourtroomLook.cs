using System;
using System.Collections.Generic;
using System.Globalization;
using System.Reflection;
using System.Text;
using UnityEngine;

namespace NizamEQanoon.Unity
{
    // Every number the room's look turns on, in one place (D-430). The automation's "tune" command changes them in a running
    // player, so a light or a grade is judged on the picture and only then written here.
    public static class CourtroomLook
    {
        // light
        public static float Sun = 1.35f, SunPitch = 34f, SunYaw = -62f, Softbox = 2.1f, Sky = 1.6f, Fill = 1.7f, Lamps = 1f, Rims = 1.4f, Ambient = 1.75f, Reflections = .9f;
        public static float PanelGlow = 2.2f, LampGlow = 2.4f, Outside = 1.7f;
        // the air
        public static float Shafts = .028f, Haze = .0035f;
        // surfaces: 1 is as each material was given
        public static float Vary = 1f, Polish = 1f, Relief = 1f, Dust = 1f;
        // the camera
        public static float Exposure = .15f, Contrast = 2f, Saturation = -10f, Temperature = 0f, Bloom = .5f, BloomFrom = 1.1f, Vignette = .2f, Occlusion = .7f, Aperture = 2.6f, Lens = 60f, Grain = .12f;
        public static event Action Changed;

        public static string Tune(string text)
        {
            foreach (var pair in (text ?? string.Empty).Split(new[] { ';' }, StringSplitOptions.RemoveEmptyEntries))
            {
                var parts = pair.Split('='); var field = typeof(CourtroomLook).GetField(parts[0].Trim(), BindingFlags.Public | BindingFlags.Static);
                if (field == null || parts.Length != 2) throw new ArgumentException("no such setting: " + pair);
                field.SetValue(null, float.Parse(parts[1], CultureInfo.InvariantCulture));
            }
            Changed?.Invoke();
            var all = new List<string>();
            foreach (var field in typeof(CourtroomLook).GetFields(BindingFlags.Public | BindingFlags.Static)) if (field.FieldType == typeof(float)) all.Add(string.Format(CultureInfo.InvariantCulture, "{0}={1}", field.Name, field.GetValue(null)));
            return string.Join(";", all);
        }

        /// <summary>What the room is made of: each renderer's place, size and materials (automation only).</summary>
        public static string Describe(string part)
        {
            var lines = new StringBuilder();
            foreach (var renderer in UnityEngine.Object.FindObjectsByType<Renderer>(FindObjectsInactive.Exclude, FindObjectsSortMode.InstanceID))
            {
                if (!renderer.enabled || !string.IsNullOrEmpty(part) && renderer.name.IndexOf(part, StringComparison.OrdinalIgnoreCase) < 0) continue;
                var names = new List<string>(); foreach (var material in renderer.sharedMaterials) names.Add(material == null ? "none" : material.name + "<" + material.shader.name + ">");
                lines.Append(renderer.name).Append(" | c").Append(renderer.bounds.center.ToString("F2")).Append(" s").Append(renderer.bounds.size.ToString("F2")).Append(" | ").Append(string.Join(", ", names)).Append(" | ").Append(renderer.shadowCastingMode).Append('\n');
            }
            return lines.ToString();
        }
    }
}
