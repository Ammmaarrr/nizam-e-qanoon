using UnityEngine;
using UnityEngine.Rendering.PostProcessing;

namespace NizamEQanoon.Unity
{
    [DisallowMultipleComponent, RequireComponent(typeof(Camera))]
    public sealed class CourtroomSceneFinish : MonoBehaviour
    {
        // Layer 30 is reserved for this volume; the camera's culling mask is unchanged.
        const int VolumeLayer = 30;
        PostProcessLayer layer;
        PostProcessVolume volume;
        PostProcessProfile profile;
        Bloom bloom; ColorGrading grade; Vignette vignette; AmbientOcclusion occlusion; CourtroomShafts shafts; DepthOfField lens; Grain grain;
        CourtroomCameraController director; float focus = 9f;

        void Awake()
        {
            var resources = Resources.Load<PostProcessResources>("CourtroomPostProcessResources");
            if (resources == null)
            {
                Debug.LogError("Courtroom post-process resources are missing.", this);
                enabled = false;
                return;
            }
            var camera = GetComponent<Camera>();
            camera.allowHDR = true;
            layer = gameObject.AddComponent<PostProcessLayer>();
            layer.Init(resources);
            layer.volumeLayer = 1 << VolumeLayer;
            layer.volumeTrigger = transform;
            layer.antialiasingMode = PostProcessLayer.Antialiasing.SubpixelMorphologicalAntialiasing;
            layer.subpixelMorphologicalAntialiasing.quality = SubpixelMorphologicalAntialiasing.Quality.High;

            profile = ScriptableObject.CreateInstance<PostProcessProfile>();
            profile.name = "Courtroom warm civic finish (runtime)";
            bloom = profile.AddSettings<Bloom>(); bloom.enabled.Override(true); bloom.softKnee.Override(.6f); bloom.diffusion.Override(6.5f); bloom.color.Override(new Color(1f, .96f, .90f));
            grade = profile.AddSettings<ColorGrading>(); grade.enabled.Override(true); grade.gradingMode.Override(GradingMode.HighDefinitionRange); grade.tonemapper.Override(Tonemapper.ACES);
            vignette = profile.AddSettings<Vignette>(); vignette.enabled.Override(true); vignette.smoothness.Override(.45f); vignette.roundness.Override(1f);
            occlusion = profile.AddSettings<AmbientOcclusion>(); occlusion.enabled.Override(true); occlusion.mode.Override(AmbientOcclusionMode.ScalableAmbientObscurance); occlusion.radius.Override(.35f); occlusion.ambientOnly.Override(false);
            shafts = profile.AddSettings<CourtroomShafts>(); shafts.enabled.Override(true);
            lens = profile.AddSettings<DepthOfField>(); lens.kernelSize.Override(KernelSize.Small);
            grain = profile.AddSettings<Grain>(); grain.colored.Override(false); grain.size.Override(1.1f); grain.lumContrib.Override(.75f);
            Shade(); CourtroomLook.Changed += Shade; CourtroomQuality.Changed += Shade;

            // Diagnostic switches; no effect unless the probe file exists on the device (see CourtroomRenderProbe).
            if (CourtroomRenderProbe.TryFlag("ao", out var aoOn)) occlusion.enabled.Override(aoOn);
            if (CourtroomRenderProbe.TryFlag("smaa", out var smaaOn))
                layer.antialiasingMode = smaaOn ? PostProcessLayer.Antialiasing.SubpixelMorphologicalAntialiasing : PostProcessLayer.Antialiasing.None;
            if (CourtroomRenderProbe.TryFlag("postfx", out var postOn) && !postOn) { enabled = false; Destroy(layer); return; }

            var holder = new GameObject("Courtroom scene finish") { layer = VolumeLayer };
            holder.transform.SetParent(transform, false);
            volume = holder.AddComponent<PostProcessVolume>();
            volume.isGlobal = true;
            volume.priority = 10f;
            volume.sharedProfile = profile;
        }

        // The look's numbers and the player's level of detail onto the camera (D-430).
        void Shade()
        {
            var level = CourtroomQuality.Level;
            bloom.intensity.Override(CourtroomLook.Bloom); bloom.threshold.Override(CourtroomLook.BloomFrom); bloom.fastMode.Override(level < 2);
            grade.postExposure.Override(CourtroomLook.Exposure); grade.temperature.Override(CourtroomLook.Temperature); grade.saturation.Override(CourtroomLook.Saturation); grade.contrast.Override(CourtroomLook.Contrast);
            vignette.intensity.Override(CourtroomLook.Vignette);
            occlusion.intensity.Override(CourtroomLook.Occlusion); occlusion.quality.Override(level == 0 ? AmbientOcclusionQuality.Low : AmbientOcclusionQuality.Medium);
            shafts.amount.Override(level == 0 ? 0f : CourtroomLook.Shafts); shafts.haze.Override(CourtroomLook.Haze); shafts.steps.Override(level == 2 ? 10 : 6);
            lens.kernelSize.Override(level == 2 ? KernelSize.Medium : KernelSize.Small); lens.focalLength.Override(CourtroomLook.Lens);
            grain.enabled.Override(level == 2 && CourtroomLook.Grain > 0f); grain.intensity.Override(CourtroomLook.Grain);
            layer.antialiasingMode = level == 0 ? PostProcessLayer.Antialiasing.FastApproximateAntialiasing : PostProcessLayer.Antialiasing.SubpixelMorphologicalAntialiasing;
        }

        // The lens follows the person the shot is of, a little behind the cut, as a focus puller does; a view of the whole court is sharp.
        void LateUpdate()
        {
            if (lens == null) return; if (CourtroomQuality.Level == 0) { lens.enabled.Override(false); return; }
            if (director == null) director = FindFirstObjectByType<CourtroomCameraController>();
            var close = director != null && director.FocusPoint(out var point); var wanted = 9f;
            if (close) { director.FocusPoint(out point); wanted = Mathf.Max(.6f, Vector3.Dot(point - transform.position, transform.forward)); close = wanted < 7f; }
            focus = Mathf.Lerp(focus, wanted, 1f - Mathf.Exp(-Time.unscaledDeltaTime * 7f));
            lens.enabled.Override(close); lens.focusDistance.Override(focus); lens.aperture.Override(CourtroomLook.Aperture * Mathf.Lerp(1f, 2.2f, Mathf.InverseLerp(2.5f, 7f, wanted)));
        }

        void OnEnable()
        {
            if (layer != null) layer.enabled = true;
            if (volume != null) volume.enabled = true;
        }

        void OnDisable()
        {
            if (layer != null) layer.enabled = false;
            if (volume != null) volume.enabled = false;
        }

        void OnDestroy()
        {
            CourtroomLook.Changed -= Shade; CourtroomQuality.Changed -= Shade;
            if (volume != null) Destroy(volume.gameObject);
            if (layer != null) Destroy(layer);
            if (profile == null) return;
            foreach (var setting in profile.settings) Destroy(setting);
            Destroy(profile);
        }
    }
}
