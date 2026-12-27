using System;
using UnityEngine;

namespace NizamEQanoon.Unity
{
    /// <summary>
    /// Where the courtroom service is, as the launcher said (D-421). The Nizam app opens this app with the address it
    /// was built for in the intent extra "nq_backend_url", so the phone has one setting, not two. A developer's
    /// NQ_UNITY_BACKEND_URL still wins; with neither, the Resources configs stand.
    /// </summary>
    public static class LaunchSettings
    {
        public const string IntentExtra = "nq_backend_url";
        private static bool read;
        private static string backend;

        /// <summary>The courtroom service's origin (no trailing slash), or null when nothing was given.</summary>
        public static string BackendUrl
        {
            get
            {
                if (!read)
                {
                    read = true;
                    backend = Clean(Environment.GetEnvironmentVariable("NQ_UNITY_BACKEND_URL")) ?? Clean(FromIntent());
                }
                return backend;
            }
        }

        /// <summary>A configured service URL moved onto the launcher's origin, keeping its path (/voice/tts stays).</summary>
        public static string Rebase(string configured) => Rebase(configured, BackendUrl);

        public static string Rebase(string configured, string origin)
        {
            if (string.IsNullOrWhiteSpace(configured) || string.IsNullOrWhiteSpace(origin)) return configured;
            if (!Uri.TryCreate(configured, UriKind.Absolute, out var uri)) return configured;
            return origin.TrimEnd('/') + uri.PathAndQuery;
        }

        public static string Clean(string value)
        {
            if (string.IsNullOrWhiteSpace(value)) return null;
            value = value.Trim().TrimEnd('/');
            return Uri.TryCreate(value, UriKind.Absolute, out var uri) && (uri.Scheme == "http" || uri.Scheme == "https") ? value : null;
        }

        private static string FromIntent()
        {
#if UNITY_ANDROID && !UNITY_EDITOR
            try
            {
                using var player = new AndroidJavaClass("com.unity3d.player.UnityPlayer");
                using var activity = player.GetStatic<AndroidJavaObject>("currentActivity");
                using var intent = activity.Call<AndroidJavaObject>("getIntent");
                return intent?.Call<string>("getStringExtra", IntentExtra);
            }
            catch (Exception e)
            {
                Debug.LogWarning($"The launcher's courtroom address could not be read: {e.Message}");
            }
#endif
            return null;
        }
    }
}
