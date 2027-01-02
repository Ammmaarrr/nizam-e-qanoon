using System;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.PostProcessing;

namespace NizamEQanoon.Unity
{
    // The sun shafts as one effect of the camera's Post Processing stack (D-430): before the stack, so focus and bloom act on them too.
    [Serializable]
    [PostProcess(typeof(CourtroomShaftsRenderer), PostProcessEvent.BeforeStack, "Courtroom/Shafts", false)]
    public sealed class CourtroomShafts : PostProcessEffectSettings
    {
        public FloatParameter amount = new FloatParameter { value = 0f };
        public FloatParameter haze = new FloatParameter { value = 0f };
        public IntParameter steps = new IntParameter { value = 6 };
        public override bool IsEnabledAndSupported(PostProcessRenderContext context) => enabled.value && (amount.value > 0f || haze.value > 0f) && CourtroomLighting.Current != null;
    }

    public sealed class CourtroomShaftsRenderer : PostProcessEffectRenderer<CourtroomShafts>
    {
        private static readonly int Target = UnityEngine.Shader.PropertyToID("_ShaftTex");
        private Shader shader;
        public override DepthTextureMode GetCameraFlags() => DepthTextureMode.Depth;
        public override void Render(PostProcessRenderContext context)
        {
            if (shader == null) shader = Resources.Load<Shader>("Art/Environment/Shaders/CourtroomShafts");
            var command = context.command; if (shader == null) { command.BlitFullscreenTriangle(context.source, context.destination); return; }
            var sheet = context.propertySheets.Get(shader); var camera = context.camera; var eye = camera.transform; var tall = Mathf.Tan(camera.fieldOfView * Mathf.Deg2Rad * .5f);
            sheet.properties.SetVector("_EyePlace", eye.position); sheet.properties.SetVector("_EyeForward", eye.forward); sheet.properties.SetVector("_EyeUp", eye.up * tall); sheet.properties.SetVector("_EyeRight", eye.right * tall * camera.aspect);
            sheet.properties.SetFloat("_Amount", settings.amount); sheet.properties.SetFloat("_Haze", settings.haze); sheet.properties.SetVector("_HazeTint", (Vector4)(new Color(.42f, .40f, .37f))); sheet.properties.SetInt("_Steps", Mathf.Max(1, settings.steps));
            command.BeginSample("CourtroomShafts");
            context.GetScreenSpaceTemporaryRT(command, Target, 0, RenderTextureFormat.ARGBHalf, RenderTextureReadWrite.Linear, FilterMode.Bilinear, context.width / 2, context.height / 2);
            command.BlitFullscreenTriangle(context.source, Target, sheet, 0);
            command.BlitFullscreenTriangle(context.source, context.destination, sheet, 1);
            command.ReleaseTemporaryRT(Target);
            command.EndSample("CourtroomShafts");
        }
    }
}
