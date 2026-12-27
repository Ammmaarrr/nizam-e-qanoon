using System;
using UnityEditor;
using UnityEditor.Build;
using UnityEditor.Build.Reporting;
using UnityEngine;

/// <summary>
/// Builds the courtroom as the Android app that the Nizam-e-Qanoon app opens.
/// Batch: Unity -batchmode -quit -projectPath unity -buildTarget Android -executeMethod BuildNomosphereAndroid.Build
/// SDK, NDK and JDK come from NQ_ANDROID_SDK, NQ_ANDROID_NDK and NQ_ANDROID_JDK when set.
/// The device reaches the courtroom service on its own 127.0.0.1 through: adb reverse tcp:8100 tcp:8100
/// </summary>
public static class BuildNomosphereAndroid
{
    public const string PackageName = "pk.nizam.nomosphere";
    private const string Output = "Builds/nomosphere.apk";

    public static void Build()
    {
#if UNITY_ANDROID
        Point("NQ_ANDROID_SDK", path => UnityEditor.Android.AndroidExternalToolsSettings.sdkRootPath = path);
        Point("NQ_ANDROID_NDK", path => UnityEditor.Android.AndroidExternalToolsSettings.ndkRootPath = path);
        Point("NQ_ANDROID_JDK", path => UnityEditor.Android.AndroidExternalToolsSettings.jdkRootPath = path);
#endif
        PlayerSettings.productName = "Nomosphere";
        PlayerSettings.SetApplicationIdentifier(NamedBuildTarget.Android, PackageName);
        PlayerSettings.SetScriptingBackend(NamedBuildTarget.Android, ScriptingImplementation.IL2CPP);
        // Phones are ARM64. NQ_ANDROID_X86_64=1 adds x86_64 so an emulator runs it natively (a larger file).
        PlayerSettings.Android.targetArchitectures = Environment.GetEnvironmentVariable("NQ_ANDROID_X86_64") == "1"
            ? AndroidArchitecture.ARM64 | AndroidArchitecture.X86_64
            : AndroidArchitecture.ARM64;
        // D-421: the Nizam app installs this file and offers an update when the server's version code is higher.
        PlayerSettings.bundleVersion = Environment.GetEnvironmentVariable("NQ_COURTROOM_VERSION") ?? "0.1.0";
        PlayerSettings.Android.bundleVersionCode =
            int.TryParse(Environment.GetEnvironmentVariable("NQ_COURTROOM_VERSION_CODE"), out var code) && code > 0 ? code : 1;
        // The courtroom service is plain HTTP on the developer's own machine.
        PlayerSettings.insecureHttpOption = InsecureHttpOption.AlwaysAllowed;
        PlayerSettings.Android.forceInternetPermission = true;
        PlayerSettings.defaultInterfaceOrientation = UIOrientation.LandscapeLeft;
        // D-421: OpenGL ES 3 first, Vulkan only where ES 3 is missing. With Unity's automatic choice the player took
        // Vulkan and its graphics thread crashed 16 s after start on the Android 16 emulator, twice; with ES it ran.
        PlayerSettings.SetUseDefaultGraphicsAPIs(BuildTarget.Android, false);
        PlayerSettings.SetGraphicsAPIs(BuildTarget.Android,
            new[] { UnityEngine.Rendering.GraphicsDeviceType.OpenGLES3, UnityEngine.Rendering.GraphicsDeviceType.Vulkan });

        var report = BuildPipeline.BuildPlayer(new BuildPlayerOptions
        {
            scenes = new[] { "Assets/Scenes/CourtroomPrototype.unity" },
            locationPathName = Output,
            target = BuildTarget.Android,
        });
        var summary = report.summary;
        Debug.Log($"NQ_BUILD result={summary.result} errors={summary.totalErrors} bytes={summary.totalSize} output={Output}");
        if (summary.result == BuildResult.Succeeded)
        {
            // the API reads this beside the file (nizam/api/companion.py); it hashes the file itself
            System.IO.File.WriteAllText(Output + ".json",
                $"{{\"version\": \"{PlayerSettings.bundleVersion}\", \"version_code\": {PlayerSettings.Android.bundleVersionCode}}}\n");
        }
        if (Application.isBatchMode) EditorApplication.Exit(summary.result == BuildResult.Succeeded ? 0 : 1);
    }

    private static void Point(string variable, Action<string> assign)
    {
        var path = Environment.GetEnvironmentVariable(variable);
        if (!string.IsNullOrEmpty(path)) assign(path);
    }
}
