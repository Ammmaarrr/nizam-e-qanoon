// Clear glass (D-430): it is seen by what it reflects and by its darker edge.
Shader "Courtroom/Glass"
{
    SubShader
    {
        Tags { "Queue"="Transparent+10" "RenderType"="Transparent" }
        Pass
        {
            Blend One OneMinusSrcAlpha ZWrite Off Cull Off
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma target 3.0
            #include "UnityCG.cginc"
            #include "CourtroomSun.cginc"
            struct v2f { float4 pos : SV_POSITION; float3 world : TEXCOORD1; float3 normal : TEXCOORD2; };
            v2f vert(appdata_base v) { v2f o; o.pos = UnityObjectToClipPos(v.vertex); o.world = mul(unity_ObjectToWorld, v.vertex).xyz; o.normal = UnityObjectToWorldNormal(v.normal); return o; }
            half4 frag(v2f i) : SV_Target
            {
                float3 n = normalize(i.normal), v = normalize(_WorldSpaceCameraPos - i.world); if (dot(n, v) < 0) n = -n;
                float edge = 1 - saturate(dot(n, v)); float fresnel = .04 + .96 * pow(edge, 5);
                half3 mirror = DecodeHDR(UNITY_SAMPLE_TEXCUBE_LOD(unity_SpecCube0, reflect(-v, n), 0), unity_SpecCube0_HDR);
                float glint = pow(saturate(dot(n, normalize(v - _SunTravel))), 180) * SunAt(i.world);
                return half4(mirror * fresnel + _SunTint * glint * 4 + half3(.55,.62,.60) * .02, saturate(fresnel + pow(edge, 3) * .28));
            }
            ENDCG
        }
    }
}
