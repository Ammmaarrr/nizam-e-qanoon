using System;
using UnityEngine;

namespace NizamEQanoon.Unity
{
    // How much the room is drawn with (D-430): the player's own choice, or one read from the graphics card the first time.
    public static class CourtroomQuality
    {
        public const string Key = "NizamEQanoon.SceneDetail";
        public static event Action Changed;
        /// <summary>Whether many of one thing are drawn in one call. Not on a phone: OpenGL ES promises a vertex shader 256 vectors, and
        /// a driver that keeps the places of the things there refuses the shader, so they would not be drawn at all (D-439).</summary>
        public static bool ManyAtOnce => !Application.isMobilePlatform && SystemInfo.supportsInstancing;
        /// <summary>0 low, 1 medium, 2 high.</summary>
        public static int Level
        {
            get => Mathf.Clamp(PlayerPrefs.GetInt(Key, Application.isMobilePlatform ? 0 : Suggested(SystemInfo.graphicsMemorySize, SystemInfo.graphicsDeviceName)), 0, 2);
            set { PlayerPrefs.SetInt(Key, Mathf.Clamp(value, 0, 2)); PlayerPrefs.Save(); Changed?.Invoke(); }
        }
        // A phone starts at the lowest setting, whatever memory it reports, and draws fewer lines than its screen has: a phone's
        // panel holds two to four times the pixels this room was measured at (D-439). The player can raise both together.
        private static readonly int[] PhoneLines = { 720, 900, 1080 };
        private static Vector2Int panel;
        public static Vector2Int PhoneSize(Vector2Int full, int level)
        {
            var lines = Mathf.Min(PhoneLines[Mathf.Clamp(level, 0, 2)], Mathf.Min(full.x, full.y));
            var share = lines / (float)Mathf.Min(full.x, full.y); return new Vector2Int(Mathf.RoundToInt(full.x * share), Mathf.RoundToInt(full.y * share));
        }
        public static void FitPhone()
        {
            if (!Application.isMobilePlatform) return;
            if (panel == default) { var native = Screen.currentResolution; panel = new Vector2Int(Mathf.Max(native.width, native.height), Mathf.Min(native.width, native.height)); Changed += FitPhone; }
            var size = PhoneSize(panel, Level); Screen.SetResolution(size.x, size.y, true);
        }
        // A card with its own memory draws everything; one built into the processor reports the computer's memory as its own
        // (this laptop's Radeon says 7.8 GB), so it is known by its name and draws the middle setting.
        public static int Suggested(int memoryMegabytes, string device) => IsBuiltIn(device) ? memoryMegabytes >= 1000 ? 1 : 0 : memoryMegabytes >= 5500 ? 2 : memoryMegabytes >= 1000 ? 1 : 0;
        private static bool IsBuiltIn(string device) => device != null && System.Text.RegularExpressions.Regex.IsMatch(device, @"Radeon(\(TM\))? (Vega \d+ )?Graphics|Intel.*(UHD|HD|Iris)|Intel\(R\) Graphics|Adreno|Mali");
    }
}
