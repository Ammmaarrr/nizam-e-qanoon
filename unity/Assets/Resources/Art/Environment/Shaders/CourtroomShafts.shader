// Sun shafts and the air of the room (D-430), a custom effect of the Post Processing package (its guide: "Writing custom effects").
// A shaft through a rectangular window is a sheared box, so each view ray is cut to it exactly and only that length is sampled:
// six samples a window look as smooth as a hundred along the whole ray. Drawn at half size, then laid back by depth.
Shader "Hidden/Courtroom/Shafts"
{
    HLSLINCLUDE
        #include "Packages/com.unity.postprocessing/PostProcessing/Shaders/StdLib.hlsl"
        #include "CourtroomSun.cginc"
        TEXTURE2D_SAMPLER2D(_MainTex, sampler_MainTex);
        TEXTURE2D_SAMPLER2D(_CameraDepthTexture, sampler_CameraDepthTexture);
        TEXTURE2D_SAMPLER2D(_ShaftTex, sampler_ShaftTex);
        TEXTURE2D_SAMPLER2D(_CourtNoise, sampler_CourtNoise);
        float4 _MainTex_TexelSize, _ShaftTex_TexelSize;
        float3 _EyeRight, _EyeUp, _EyeForward, _EyePlace; float _Amount, _Haze; float3 _HazeTint; int _Steps;

        float EyeDepth(float2 uv) { return LinearEyeDepth(SAMPLE_DEPTH_TEXTURE_LOD(_CameraDepthTexture, sampler_CameraDepthTexture, uv, 0)); }

        float Mist(float3 p)
        {
            float t = _Time.y;
            float a = SAMPLE_TEXTURE2D_LOD(_CourtNoise, sampler_CourtNoise, p.xy * float2(.16, .13) + p.z * .07 + float2(t * .006, -t * .004), 0).r;
            float b = SAMPLE_TEXTURE2D_LOD(_CourtNoise, sampler_CourtNoise, p.zy * float2(.31, .27) + p.x * .05 + float2(-t * .009, -t * .006), 0).r;
            return .35 + 1.3 * a * b * 1.6;
        }

        float4 March(VaryingsDefault i) : SV_Target
        {
            float2 screen = i.texcoord * 2 - 1;
            float3 ray = _EyeForward + _EyeRight * screen.x + _EyeUp * screen.y; // length along the view axis is 1, so t is eye depth
            float depth = min(EyeDepth(i.texcoordStereo), 40);
            float along = length(ray);
            // The ray as it moves over the window wall: linear in t.
            float3 o0 = SunOrigin(_EyePlace), o1 = SunOrigin(_EyePlace + ray), step1 = o1 - o0;
            float jitter = frac(52.9829189 * frac(dot(i.vertex.xy, float2(.06711056, .00583715))));
            float sum = 0;
            for (int w = 0; w < 3; w++)
            {
                float centre = _SunWindows[w];
                float2 dir = step1.yz; dir = abs(dir) < 1e-5 ? 1e-5 : dir;
                float2 low = (float2(_SunRoom.y - .15, centre - _SunRoom.w - .15) - o0.yz) / dir, high = (float2(_SunRoom.z + .15, centre + _SunRoom.w + .15) - o0.yz) / dir;
                float2 enter = min(low, high), leave = max(low, high);
                float t0 = max(0, max(enter.x, enter.y)), t1 = min(depth, min(leave.x, leave.y));
                if (step1.x > 1e-5) t0 = max(t0, -o0.x / step1.x); else if (step1.x < -1e-5) t1 = min(t1, -o0.x / step1.x); // this side of the wall
                float span = t1 - t0; if (span <= 0) continue;
                float slice = span / _Steps;
                for (int k = 0; k < _Steps; k++)
                {
                    float3 p = _EyePlace + ray * (t0 + (k + jitter) * slice); float3 origin = SunOrigin(p);
                    sum += SunThrough(origin, centre) * Mist(p) * exp(-origin.x * .05) * slice * along;
                }
            }
            float facing = dot(normalize(ray), -_SunTravel); const float g = .55;              // dust throws light forward (Henyey-Greenstein)
            float phase = (1 - g * g) / pow(1 + g * g - 2 * g * facing, 1.5) * .5 + .35;
            return float4(sum * phase * _Amount * _SunTint, 1);
        }

        float4 Lay(VaryingsDefault i) : SV_Target
        {
            float4 color = SAMPLE_TEXTURE2D(_MainTex, sampler_MainTex, i.texcoord);
            float depth = EyeDepth(i.texcoordStereo); float3 light = 0; float weight = 0;
            for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++)
            {
                float2 uv = i.texcoord + float2(x, y) * _ShaftTex_TexelSize.xy * 1.2;
                float near = 1 / (1 + 6 * abs(EyeDepth(uv) - depth)); light += SAMPLE_TEXTURE2D_LOD(_ShaftTex, sampler_ShaftTex, uv, 0).rgb * near; weight += near;
            }
            float haze = 1 - exp(-min(depth, 40) * _Haze);
            color.rgb = lerp(color.rgb, _HazeTint, haze) + light / weight;
            return color;
        }
    ENDHLSL
    SubShader
    {
        Cull Off ZWrite Off ZTest Always
        Pass { HLSLPROGRAM
            #pragma vertex VertDefault
            #pragma fragment March
            #pragma target 3.5
        ENDHLSL }
        Pass { HLSLPROGRAM
            #pragma vertex VertDefault
            #pragma fragment Lay
            #pragma target 3.5
        ENDHLSL }
    }
}
