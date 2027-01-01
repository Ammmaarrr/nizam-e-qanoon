using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;

namespace NizamEQanoon.Unity
{
    // Gives the interface's images the "Courtroom/Interface" shader when the player runs in linear colour (D-430), so panels keep
    // the weight they were designed with. New panels are made during play, so the canvas is looked over every other frame.
    public sealed class CourtroomInterfaceColor : MonoBehaviour
    {
        private static Material material; private readonly List<MaskableGraphic> found = new List<MaskableGraphic>();
        public static void On(Canvas canvas) { if (canvas != null && canvas.GetComponent<CourtroomInterfaceColor>() == null && QualitySettings.activeColorSpace == ColorSpace.Linear) canvas.gameObject.AddComponent<CourtroomInterfaceColor>(); }
        private void LateUpdate()
        {
            if ((Time.frameCount & 1) != 0) return;
            if (material == null) { var shader = Resources.Load<Shader>("Art/Environment/Shaders/CourtroomInterface"); if (shader == null || !shader.isSupported) { enabled = false; return; } material = new Material(shader) { name = "Courtroom interface" }; }
            GetComponentsInChildren(true, found);
            foreach (var graphic in found) if ((graphic is Image || graphic is RawImage) && graphic.material == graphic.defaultMaterial) graphic.material = material;
        }
    }
}
