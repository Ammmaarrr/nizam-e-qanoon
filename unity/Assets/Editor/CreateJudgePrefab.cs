#if UNITY_EDITOR
using System.IO;
using UnityEditor;
using UnityEditor.Animations;
using UnityEngine;

namespace NizamEQanoon.Unity.Editor
{
    // Rebuilds the runtime-loadable asset wrapper whenever the authored FBX is reimported.
    public sealed class CreateJudgePrefab : AssetPostprocessor
    {
        private const string Model = "Assets/Art/Characters/Judge/Judge.fbx";
        private const string Prefab = "Assets/Resources/Prefabs/Characters/JudgePrefab.prefab";
        private const string Controller = "Assets/Resources/Prefabs/Characters/Judge.controller";

        private static void OnPostprocessAllAssets(string[] imported, string[] deleted, string[] moved, string[] movedFrom)
        {
            foreach (var path in imported) if (path == Model) { Build(); break; }
        }

        [MenuItem("Nizam e Qanoon/Rebuild Judge Prefab")]
        public static void Build()
        {
            var model = AssetDatabase.LoadAssetAtPath<GameObject>(Model); if (model == null) return;
            Directory.CreateDirectory(Path.GetDirectoryName(Prefab));
            AssetDatabase.DeleteAsset(Controller);
            var controller = AnimatorController.CreateAnimatorControllerAtPath(Controller);
            var stateMachine = controller.layers[0].stateMachine;
            var root = new GameObject("JudgePrefab");
            PrefabUtility.InstantiatePrefab(model, root.transform);
            root.AddComponent<CourtroomCharacterController>();
            var animator = root.AddComponent<Animator>(); animator.runtimeAnimatorController = controller;
            foreach (var clip in AssetDatabase.LoadAllAssetsAtPath(Model))
                if (clip is AnimationClip value && !value.name.StartsWith("__preview__"))
                {
                    var logicalName = value.name.Contains("|") ? value.name.Substring(value.name.IndexOf('|') + 1) : value.name;
                    var state = stateMachine.AddState(logicalName); state.motion = value;
                }
            root.AddComponent<JudgeAnimationBinding>();
            PrefabUtility.SaveAsPrefabAsset(root, Prefab);
            Object.DestroyImmediate(root);
        }
    }
}
#endif
