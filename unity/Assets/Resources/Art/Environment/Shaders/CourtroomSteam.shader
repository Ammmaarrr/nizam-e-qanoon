// Steam over a cup (D-430): a small box of vapour, sampled through its depth. It rises, widens, tears and thins.
Shader "Courtroom/Steam"
{
    Properties { _Amount ("Amount", Float) = 1 }
    SubShader
    {
        Tags { "Queue"="Transparent+20" "RenderType"="Transparent" "DisableBatching"="True" }
        Pass
        {
            Blend One OneMinusSrcAlpha ZWrite Off Cull Front ZTest Always
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma target 3.0
            #include "UnityCG.cginc"
            #include "CourtroomSun.cginc"
            sampler2D _CourtNoise; sampler2D_float _CameraDepthTexture; float _Amount;
            struct v2f { float4 pos : SV_POSITION; float3 local : TEXCOORD0; float3 eye : TEXCOORD1; float4 screen : TEXCOORD2; float seed : TEXCOORD3; };
            v2f vert(appdata_base v)
            {
                v2f o; o.pos = UnityObjectToClipPos(v.vertex); o.local = v.vertex.xyz; o.eye = mul(unity_WorldToObject, float4(_WorldSpaceCameraPos, 1)).xyz; o.screen = ComputeScreenPos(o.pos); COMPUTE_EYEDEPTH(o.screen.z);
                o.seed = frac(unity_ObjectToWorld._m03 * 1.7 + unity_ObjectToWorld._m23 * 2.3); return o;
            }
            float Vapour(float3 p, float seed)
            {
                float h = p.y + .5, t = _Time.y; if (h < 0 || h > 1) return 0;
                float2 drift = (tex2Dlod(_CourtNoise, float4(h * .23 - t * .045 + seed, seed, 0, 0)).ra - .5) * h * .55;
                float around = length(p.xz - drift) / lerp(.15, .40, h);
                float body = saturate(1 - around * around);
                float wisps = tex2Dlod(_CourtNoise, float4(p.x * .55 + seed, h * .42 - t * .085, 0, 0)).r * tex2Dlod(_CourtNoise, float4(p.z * .6 - seed, h * .55 - t * .12, 0, 0)).r;
                return body * smoothstep(.04, .42, wisps) * smoothstep(0, .08, h) * pow(1 - h, 1.25);
            }
            half4 frag(v2f i) : SV_Target
            {
                float3 ray = i.local - i.eye; float3 inv = 1 / (abs(ray) < 1e-5 ? 1e-5 : ray);
                float3 a = (-.5 - i.eye) * inv, b = (.5 - i.eye) * inv; float t0 = max(0, max(max(min(a.x, b.x), min(a.y, b.y)), min(a.z, b.z))), t1 = 1;
                float scene = LinearEyeDepth(SAMPLE_DEPTH_TEXTURE_PROJ(_CameraDepthTexture, UNITY_PROJ_COORD(i.screen))); t1 = min(t1, scene / i.screen.z); // t is 1 at the far wall, so depth scales with it
                if (t1 <= t0) return 0;
                float jitter = frac(52.9829189 * frac(dot(i.pos.xy, float2(.06711056, .00583715)))); const int steps = 14; float slice = (t1 - t0) / steps, sum = 0;
                for (int k = 0; k < steps; k++) sum += Vapour(i.eye + ray * (t0 + (k + jitter) * slice), i.seed);
                float thick = 1 - exp(-sum * slice * length(ray) * 2.6 * _Amount);
                float3 world = mul(unity_ObjectToWorld, float4(0,0,0,1)).xyz;
                half3 lit = UNITY_LIGHTMODEL_AMBIENT.rgb * 1.6 + half3(.20,.20,.20) + _SunTint * SunAt(world) * .8;
                return half4(lit * thick, thick);
            }
            ENDCG
        }
    }
}
