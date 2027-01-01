// Water in a glass (D-430): what stands behind it is bent by its surface, and the room is caught on it. The picture behind is
// taken once a frame for every glass (a named GrabPass is shared).
Shader "Courtroom/Water"
{
    Properties { _Tint ("Tint", Color) = (.93,.97,.98,1) _Bend ("Refraction", Float) = .045 _Ripple ("Ripple", Float) = .05 }
    SubShader
    {
        Tags { "Queue"="Transparent" "RenderType"="Transparent" }
        GrabPass { "_CourtroomBehind" }
        Pass
        {
            ZWrite On
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma target 3.0
            #include "UnityCG.cginc"
            #include "CourtroomSun.cginc"
            sampler2D _CourtroomBehind, _CourtNoise; fixed4 _Tint; float _Bend, _Ripple;
            struct v2f { float4 pos : SV_POSITION; float4 grab : TEXCOORD0; float3 world : TEXCOORD1; float3 normal : TEXCOORD2; };
            v2f vert(appdata_base v) { v2f o; o.pos = UnityObjectToClipPos(v.vertex); o.grab = ComputeGrabScreenPos(o.pos); o.world = mul(unity_ObjectToWorld, v.vertex).xyz; o.normal = UnityObjectToWorldNormal(v.normal); return o; }
            half4 frag(v2f i) : SV_Target
            {
                float3 n = normalize(i.normal), v = normalize(_WorldSpaceCameraPos - i.world);
                float top = saturate(n.y * 4 - 3);
                float2 wave = tex2D(_CourtNoise, i.world.xz * 7 + _Time.y * .03).gb + tex2D(_CourtNoise, i.world.xz * 9 - _Time.y * .023).gb - 1;
                n = normalize(n + float3(wave.x, 0, wave.y) * _Ripple * (1 + 3 * top));
                float3 eye = mul((float3x3)UNITY_MATRIX_V, n);
                float2 at = i.grab.xy / i.grab.w; float far = max(1, i.grab.w);
                // Red, green and blue bend by slightly different amounts, as they do at a glass's edge.
                float2 bend = eye.xy * _Bend / far;
                half3 behind = half3(tex2D(_CourtroomBehind, at - bend * .94).r, tex2D(_CourtroomBehind, at - bend).g, tex2D(_CourtroomBehind, at - bend * 1.06).b) * _Tint.rgb;
                float fresnel = .02 + .98 * pow(1 - saturate(dot(n, v)), 5);
                half4 sky = UNITY_SAMPLE_TEXCUBE_LOD(unity_SpecCube0, reflect(-v, n), 0); half3 mirror = DecodeHDR(sky, unity_SpecCube0_HDR);
                float glint = pow(saturate(dot(n, normalize(v - _SunTravel))), 220) * SunAt(i.world);
                return half4(lerp(behind, mirror, fresnel) + _SunTint * glint * 3, 1);
            }
            ENDCG
        }
    }
}
