using System;
using UnityEditor;
using UnityEditor.Build.Reporting;
using UnityEngine;

/// <summary>
/// Builds the courtroom as a Windows player, for playing it on a desktop and for checking it from a terminal (D-410, D-429).
/// Batch: Unity -batchmode -quit -projectPath unity -buildTarget Win64 -executeMethod BuildNomosphereWindows.Build
/// The folder comes from NQ_WINDOWS_BUILD, or Builds/windows.
/// </summary>
public static class BuildNomosphereWindows
{
    public static void Build()
    {
        var folder = Environment.GetEnvironmentVariable("NQ_WINDOWS_BUILD");
        var output = (string.IsNullOrEmpty(folder) ? "Builds/windows" : folder) + "/Nomosphere.exe";
        // Set here, not left to what the project says: the Android build renames the project, and the player keeps its settings and
        // practice record under this name.
        PlayerSettings.productName = "Nomosphere";
        var report = BuildPipeline.BuildPlayer(new BuildPlayerOptions
        {
            scenes = new[] { "Assets/Scenes/CourtroomPrototype.unity" },
            locationPathName = output,
            target = BuildTarget.StandaloneWindows64,
        });
        var summary = report.summary;
        Debug.Log($"NQ_BUILD result={summary.result} errors={summary.totalErrors} seconds={summary.totalTime.TotalSeconds:F0} bytes={summary.totalSize} output={output}");
        if (Application.isBatchMode) EditorApplication.Exit(summary.result == BuildResult.Succeeded ? 0 : 1);
    }
}
