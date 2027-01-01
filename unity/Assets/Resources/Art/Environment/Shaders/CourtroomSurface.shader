// The room's own surface (D-430): the Standard lighting model with what a photograph shows and a flat material does not.
// One generated noise map (CourtroomSurfaces.Noise) laid over the world, not over each object's UVs, gives every board, wall
// and slab its own colour, its own polish and its own fine relief; dust settles on what faces up; the cut edges of paper show leaves.
// The relief is added as a surface gradient, n' = n - grad(h) (Mikkelsen, JCGT 9(3), 2020), with the slopes read from the map
// rather than from ddx/ddy, which are constant over 2x2 pixels and look blocky close up.
// No keywords: a shader_feature turned on only at run time would be stripped from the build.
Shader "Courtroom/Surface"
{
    Properties
    {
        _Color ("Tint", Color) = (1,1,1,1)
        _MainTex ("Albedo", 2D) = "white" {}
        _BumpMap ("Normal", 2D) = "bump" {}
        _BumpScale ("Normal strength", Float) = 1
        _RoughMap ("Roughness photograph", 2D) = "gray" {}
        _RoughPhoto ("Roughness photograph strength", Range(0,1)) = 0
        _Glossiness ("Smoothness", Range(0,1)) = 0.3
        _Metallic ("Metallic", Range(0,1)) = 0
        _EmissionMap ("Emission", 2D) = "white" {}
        [HDR] _EmissionColor ("Emission tint", Color) = (0,0,0,0)
        _Size ("Metres per noise repeat", Float) = 0.8
        _Vary ("Colour variation", Range(0,1)) = 0.12
        _RoughVary ("Polish variation", Range(0,1)) = 0.18
        _Micro ("Fine relief", Range(0,1)) = 0.12
        _Dust ("Dust on what faces up", Range(0,1)) = 0.06
        _Leaves ("Paper leaves on the cut edge", Range(0,1)) = 0
        [Enum(UnityEngine.Rendering.CullMode)] _Cull ("Cull", Float) = 2
    }
    SubShader
    {
        Tags { "RenderType"="Opaque" }
        Cull [_Cull]
        CGPROGRAM
        #pragma surface surf Standard fullforwardshadows addshadow
        #pragma target 3.5
        #include "UnityStandardUtils.cginc"
        sampler2D _MainTex, _BumpMap, _EmissionMap, _RoughMap, _CourtNoise;
        fixed4 _Color; half4 _EmissionColor;
        half _Glossiness, _Metallic, _BumpScale, _RoughPhoto, _Vary, _RoughVary, _Micro, _Dust, _Leaves; float _Size;
        float4 _CourtLook; // x colour, y polish, z relief, w dust: the whole room at once, set by CourtroomSurfaces (1 = as authored)
        struct Input { float2 uv_MainTex; float2 uv_BumpMap; float3 worldPos; float3 worldNormal; float facing : VFACE; INTERNAL_DATA };
        void surf(Input IN, inout SurfaceOutputStandard o)
        {
            half3 mapped = UnpackScaleNormal(tex2D(_BumpMap, IN.uv_BumpMap), _BumpScale);
            half side = IN.facing >= 0 ? 1 : -1; mapped.z *= side;
            float3 flat3 = WorldNormalVector(IN, float3(0, 0, side)); float3 along = abs(flat3);
            // The plane the surface lies closest to.
            float2 p; float3 u, v;
            if (along.y > along.x && along.y > along.z) { p = IN.worldPos.xz; u = float3(1,0,0); v = float3(0,0,1); }
            else if (along.x > along.z) { p = IN.worldPos.zy; u = float3(0,0,1); v = float3(0,1,0); }
            else { p = IN.worldPos.xy; u = float3(1,0,0); v = float3(0,1,0); }
            half4 broad = tex2D(_CourtNoise, p / (_Size * 6.7));                 // r height, gb slope, a slow mottling
            half4 middle = tex2D(_CourtNoise, p / _Size + .37);
            half4 fine = tex2D(_CourtNoise, p / (_Size * .17) + .71);

            half3 albedo = tex2D(_MainTex, IN.uv_MainTex).rgb * _Color.rgb;
            half tone = (broad.a - .5) * 1.3 + (middle.r - .5) * .7 + (fine.r - .5) * .35;
            albedo *= saturate(1 + _Vary * _CourtLook.x * tone * 2 * half3(1, .97, .92) );
            half smooth = _Glossiness;
            smooth = lerp(smooth, saturate(smooth * (1.75 - 1.5 * tex2D(_RoughMap, IN.uv_MainTex).r)), _RoughPhoto);
            smooth -= _RoughVary * _CourtLook.y * ((middle.a - .5) * 1.2 + (fine.r - .5) * .5 + (broad.r - .5) * .6);

            half3 n = WorldNormalVector(IN, mapped);
            float2 slope = (middle.gb - .5) * .8 + (fine.gb - .5) * 1.4;
            // The cut edge of a bundle: leaves are thin across and long along, so the map is read stretched.
            half upright = 1 - smoothstep(.4, .7, along.y);
            half4 leaf = tex2D(_CourtNoise, float2(p.x * .35, p.y * 9.0));
            albedo *= 1 - _Leaves * upright * saturate((leaf.r - .42) * 2.6) * .55;
            slope.y += _Leaves * upright * (leaf.b - .5) * 5;
            n = normalize(n - (_Micro * _CourtLook.z + _Leaves * upright * .25) * 2 * (slope.x * u + slope.y * v));

            half settled = saturate((flat3.y - .7) * 3.3) * _Dust * _CourtLook.w * saturate(.25 + middle.a * 1.1);
            albedo = lerp(albedo, half3(.42, .37, .30), settled);
            smooth *= 1 - settled * 1.6;

            o.Albedo = albedo;
            // Back to tangent space through the three axes; the passes without a tangent frame get their one normal three times and ignore it.
            o.Normal = normalize(half3(dot(n, WorldNormalVector(IN, half3(1,0,0))), dot(n, WorldNormalVector(IN, half3(0,1,0))), dot(n, WorldNormalVector(IN, half3(0,0,1)))) + half3(0,0,1e-4));
            o.Smoothness = clamp(smooth, .02, .96);
            o.Metallic = _Metallic;
            o.Emission = tex2D(_EmissionMap, IN.uv_MainTex).rgb * _EmissionColor.rgb;
            o.Alpha = 1;
        }
        ENDCG
    }
    FallBack "Standard"
}
