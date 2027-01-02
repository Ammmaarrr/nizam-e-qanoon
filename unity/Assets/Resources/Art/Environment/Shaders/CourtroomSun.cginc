// Where the sun gets into the room (D-430): the three right-hand windows, as rectangles on one wall. A point in the room is in a
// shaft when, followed back along the sun, it leaves through one of them. Set by CourtroomLighting.
float3 _SunTravel;      // the way the light goes
float4 _SunRoom;        // x the wall, y sill, z head, w half width
float4 _SunWindows;     // xyz each window's centre along the wall
float3 _SunTint;

// The point on the window wall this one is lit from: x metres travelled, y height, z along the wall.
float3 SunOrigin(float3 p) { float s = (p.x - _SunRoom.x) / _SunTravel.x; return float3(s, p.y - _SunTravel.y * s, p.z - _SunTravel.z * s); }

// How much of the sun reaches a point through the window at `centre`; the edge widens with distance, as a penumbra does.
float SunThrough(float3 origin, float centre)
{
    float soft = .03 + origin.x * .012;
    float2 inside = float2(_SunRoom.w - abs(origin.z - centre), min(origin.y - _SunRoom.y, _SunRoom.z - origin.y));
    float2 lit = smoothstep(-soft, soft, inside);
    float mullion = 1 - .55 * (1 - smoothstep(.03, .05 + soft, abs(origin.z - centre)));          // the upright in the middle
    float rows = abs(frac((origin.y - _SunRoom.y) / 2.05 + .5) - .5) * 2.05;                        // and the cross bars
    return lit.x * lit.y * mullion * (1 - .45 * (1 - smoothstep(.03, .05 + soft, rows)));
}
float SunAt(float3 p) { float3 o = SunOrigin(p); return SunThrough(o, _SunWindows.x) + SunThrough(o, _SunWindows.y) + SunThrough(o, _SunWindows.z); }
