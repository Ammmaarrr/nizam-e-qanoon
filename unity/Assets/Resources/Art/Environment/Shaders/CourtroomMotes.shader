// Dust in the light (D-430): instanced specks that drift, and are seen only where the sun crosses them.
Shader "Courtroom/Motes"
{
    SubShader
    {
        Tags { "Queue"="Transparent+30" "RenderType"="Transparent" }
        Pass
        {
            Blend One One ZWrite Off Cull Off
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma target 3.5
            #pragma multi_compile_instancing
            #include "UnityCG.cginc"
            #include "CourtroomSun.cginc"
            struct v2f { float4 pos : SV_POSITION; float2 uv : TEXCOORD0; float light : TEXCOORD1; };
            v2f vert(appdata_base v)
            {
                UNITY_SETUP_INSTANCE_ID(v); v2f o; float3 home = float3(unity_ObjectToWorld._m03, unity_ObjectToWorld._m13, unity_ObjectToWorld._m23); float size = length(unity_ObjectToWorld._m00_m10_m20);
                float t = _Time.y; float3 seed = frac(home * float3(3.17, 5.31, 7.77)) * 6.28;
                float3 place = home + float3(sin(t * .11 + seed.x), sin(t * .07 + seed.y) * .8 , cos(t * .09 + seed.z)) * .55 + float3(sin(t * .47 + seed.z), sin(t * .39 + seed.x), cos(t * .53 + seed.y)) * .05;
                float3 view = mul(UNITY_MATRIX_V, float4(place, 1)).xyz; float near = saturate((-view.z - .5) * 1.2);
                size = max(size, -view.z * .00085); // never thinner than about a pixel, so it does not flicker
                float glint = .45 + .55 * sin(t * (1.1 + seed.y * .2) + seed.x * 5);
                o.light = SunAt(place) * near * glint * saturate(1.3 + view.z * .07); o.pos = mul(UNITY_MATRIX_P, float4(view + float3(v.vertex.xy * size, 0), 1)); o.uv = v.vertex.xy * 2; return o;
            }
            half4 frag(v2f i) : SV_Target { float edge = saturate(1 - dot(i.uv, i.uv)); return half4(_SunTint * i.light * edge * edge * .55, 0); }
            ENDCG
        }
    }
}
