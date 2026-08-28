#if UNITY_EDITOR
using System.IO;
using UnityEditor;
using UnityEditor.Animations;
using UnityEngine;

namespace NizamEQanoon.Unity.Editor
{
    public static class CreateCastPrefabs
    {
        [MenuItem("Nizam e Qanoon/Rebuild Courtroom Cast")]
        public static void Build()
        {
            foreach (var role in new[] { "DefenceLawyer", "Prosecutor", "Witness", "Accused", "CourtClerk", "PoliceOfficer" }) Build(role);
        }
        private static void Build(string role)
        {
            var modelPath = "Assets/Art/Characters/" + role + "/" + role + ".fbx";
            var model = AssetDatabase.LoadAssetAtPath<GameObject>(modelPath); if (model == null) return;
            var directory = "Assets/Resources/Prefabs/Characters"; Directory.CreateDirectory(directory);
            var controllerPath = directory + "/" + role + ".controller"; AssetDatabase.DeleteAsset(controllerPath);
            var controller = AnimatorController.CreateAnimatorControllerAtPath(controllerPath); var stateMachine = controller.layers[0].stateMachine;
            var root = new GameObject(role + "Prefab"); PrefabUtility.InstantiatePrefab(model, root.transform);
            root.AddComponent<CourtroomCharacterController>(); var animator = root.AddComponent<Animator>(); animator.runtimeAnimatorController = controller;
            var binding = root.AddComponent<CourtroomAnimationBinding>(); binding.Configure(role);
            foreach (var asset in AssetDatabase.LoadAllAssetsAtPath(modelPath)) if (asset is AnimationClip clip && !clip.name.StartsWith("__preview__")) { var state = stateMachine.AddState(clip.name.Contains("|") ? clip.name.Substring(clip.name.IndexOf('|') + 1) : clip.name); state.motion = clip; }
            PrefabUtility.SaveAsPrefabAsset(root, directory + "/" + role + "Prefab.prefab"); Object.DestroyImmediate(root);
        }
    }
}
#endif
