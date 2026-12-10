/**
 * A long slab of wood carved by the grid: minutes run along it, and its height is the reading. The
 * recording is a shorter, thinner piece whose underside is carved by its own hum, lying on top. Same
 * wood, light and colours as the trunk (check/trunk/shaders.ts).
 */
import { BARK, NOISE } from "../../check/trunk/shaders.ts";

/** Scene units: how long the log is, how deep the two pieces are, and how thick the recording is. */
export const LENGTH = 22;
export const DEEP = 5.6;
export const RECORDING_DEEP = 2.5;
export const RELIEF = 1.15;
export const THICK = 0.5;
const FOOT = 3.4;

const f = (n: number) => n.toFixed(4);

const SLAB = /* glsl */ `
  const float LENGTH = ${f(LENGTH)}, DEEP = ${f(DEEP)}, REC_DEEP = ${f(RECORDING_DEEP)}, RELIEF = ${f(RELIEF)}, THICK = ${f(THICK)}, FOOT = ${f(FOOT)};
  uniform sampler2D uGrid, uHum;
  uniform float uPiece;    // 0 the grid, 1 the recording
  uniform float uShare;    // the recording's length as a share of the log's
  uniform float uAt;       // where it starts, as a share of the log
  uniform float uLift;     // how high it rests, scene units
  ${BARK}
  ${NOISE}

  float level(float s) {
    return uPiece > 0.5 ? texture(uHum, vec2(clamp((s - uAt) / uShare, 0.0, 1.0), 0.5)).r : texture(uGrid, vec2(clamp(s, 0.0, 1.0), 0.5)).r;
  }
  float under(float s) { return texture(uHum, vec2((s - uAt) / uShare, 0.5)).r * RELIEF + uLift; }
  float across(float s) { return (s - 0.5) * LENGTH; }

  // The long edges are the tree's own: they wander, and the bark is still on them.
  float edge(float x, float side) { return 0.5 * (noise(vec3(x * 0.32, side * 7.0, 1.0)) - 0.5) + 0.16 * (noise(vec3(x * 1.3, side * 3.0, 5.0)) - 0.5); }

  vec3 topPoint(float s, float w) {
    float x = across(s);
    if (uPiece > 0.5) return vec3(x, level(s) * RELIEF + uLift + THICK, w * REC_DEEP * 0.5);
    float side = sign(w), rim = smoothstep(0.9, 0.95, abs(w));
    float z = side * abs(w) * (DEEP * 0.5 + edge(x, side));
    float y = level(s) * RELIEF + 0.02 * (noise(vec3(x * 2.0, z * 2.0, 1.0)) - 0.5);
    y = mix(y, y * 0.55 - 0.12 + 0.3 * (noise(vec3(x * 2.4, side, 3.0)) - 0.5), rim);
    if (abs(w) > 0.95) z += side * furrows(x * 0.2, 0.0) * smoothstep(0.95, 1.0, abs(w));
    return vec3(x, y, z);
  }
  vec3 sidePoint(float s, float y) {
    float x = across(s);
    return vec3(x, y, DEEP * 0.5 + edge(x, 1.0) + furrows(x * 0.2, y));
  }
`;

export const VERTEX = /* glsl */ `
  in float part;
  out vec3 vAt;       // s along the log, w across it or v down the side, height
  out vec3 vWorld;
  flat out int vPart;
  ${SLAB}
  void main() {
    int kind = int(part + 0.5);
    float s = uPiece > 0.5 ? uAt + position.x * uShare : position.x;
    float w = position.y;
    vec3 p;
    if (kind == 0) p = topPoint(s, w);
    else if (uPiece < 0.5) p = sidePoint(s, mix(topPoint(s, 1.0).y, -FOOT, w));
    else {
      // Its cut sides: 1 the front, 2 and 3 the ends, where position.z runs across.
      p = topPoint(s, kind == 1 ? 1.0 : position.z);
      p.y = mix(p.y, level(s) * RELIEF + uLift, w);
    }
    vAt = vec3(s, w, p.y);
    vWorld = p;
    vPart = kind;
    gl_Position = projectionMatrix * viewMatrix * vec4(p, 1.0);
  }
`;

export const FRAGMENT = /* glsl */ `
  in vec3 vAt;
  in vec3 vWorld;
  flat in int vPart;
  out vec4 colour;
  uniform vec3 uKey, uNight, uBone, uBlue, uGoldInk;
  uniform float uGold;     // 0 to 1: how far the gold has spread from the middle of the recording
  uniform float uLines;    // ring lines along the log
  uniform float uFoot;
  ${SLAB}

  float ringLines(float s) {
    float a = s * uLines, w = fwidth(a), d = abs(fract(a + 0.5) - 0.5);
    return (1.0 - smoothstep(w * 0.6, w * 1.7, d)) * smoothstep(0.55, 0.22, w);
  }
  float grain(vec3 p) { return 0.005 * noise(vec3(p.x * 14.0, p.z * 1.2, 0.0)) + 0.003 * noise(vec3(p.xz * 24.0, 2.0)); }

  vec3 normalAt(float s, float w) {
    if (vPart == 0) {
      float es = 0.0006, ew = 0.006;
      vec3 o = topPoint(s, w), a = topPoint(s + es, w), b = topPoint(s, w + ew);
      float rough = 1.0 - 0.85 * uPiece * uGold;
      o.y += rough * grain(o); a.y += rough * grain(a); b.y += rough * grain(b);
      return normalize(cross(b - o, a - o));
    }
    if (uPiece < 0.5) {
      vec3 o = sidePoint(s, vAt.z), a = sidePoint(s + 0.0008, vAt.z), b = sidePoint(s, vAt.z + 0.015);
      return normalize(cross(a - o, b - o));
    }
    vec3 n = vPart == 1 ? vec3(0.0, 0.0, 1.0) : vec3(vPart == 2 ? -1.0 : 1.0, 0.0, 0.0);
    float e = noise(vec3(s * 900.0, vAt.z * 1.2, 3.0)) - 0.5;
    return normalize(n + vec3(vPart == 1 ? e * 0.35 : 0.0, 0.0, vPart == 1 ? 0.0 : e * 0.35));
  }

  // The recording's shadow on the grid: follow the light up to its underside and see whether it is there.
  float shadow(vec3 p) {
    if (uPiece > 0.5) return 1.0;
    float up = max(uLift + level(vAt.x) * RELIEF + 0.12 - p.y, 0.0) + 0.1;
    vec3 q = p + uKey * (up / uKey.y);
    float soft = 0.07 + 0.35 * up;
    float s = q.x / LENGTH + 0.5;
    float inX = smoothstep(-soft, soft, (s - uAt) * LENGTH) * smoothstep(-soft, soft, (uAt + uShare - s) * LENGTH);
    float inZ = smoothstep(soft, -soft, abs(q.z) - REC_DEEP * 0.5);
    return 1.0 - 0.94 * inX * inZ;
  }

  vec3 room(vec3 d) {
    float box = smoothstep(0.5, 0.95, dot(d, uKey));
    float strip = smoothstep(0.18, 0.0, abs(d.y - 0.5 + 0.3 * d.x));
    return vec3(0.05) + vec3(1.0, 0.97, 0.92) * (2.1 * box + 0.6 * strip) + 0.34 * smoothstep(-0.1, 1.0, d.y);
  }

  void main() {
    float s = vAt.x, w = vAt.y;
    bool top = vPart == 0;
    vec3 n = normalAt(s, w), eye = normalize(cameraPosition - vWorld);
    float bark = uPiece > 0.5 ? 0.0 : top ? smoothstep(0.9, 0.93, abs(w)) : 1.0;
    float wood = 1.0 - bark, lv = level(s);
    float low = smoothstep(0.35, -0.9, lv);
    float lines = ringLines(s) * wood;

    vec3 base = uBone * mix(1.0, 0.5, low) * (0.9 + 0.2 * noise(vec3(s * 420.0, w * 5.0, 4.0)));
    if (uPiece < 0.5) base = mix(base, uBlue * 0.8, 0.82 * low);
    float furrow = bark > 0.0 ? furrows(vWorld.x * 0.2, vAt.z) : 0.0;
    base = mix(base, uBone * mix(0.1, 0.36, smoothstep(-0.32, 0.12, furrow)), bark);
    base *= 1.0 - 0.8 * lines;

    float key = max(dot(n, uKey), 0.0), shade = shadow(vWorld);
    float cavity = top ? clamp(1.0 + 1.4 * (lv - 0.5 * (level(s - 0.02) + level(s + 0.02))), 0.35, 1.25) : uPiece > 0.5 ? 1.0 : smoothstep(-0.36, 0.06, furrow);
    float fill = (0.035 + 0.06 * (0.5 + 0.5 * n.y)) * cavity;
    vec3 light = vec3(1.0, 0.975, 0.94) * 1.75 * mix(key, key * key, 0.6) * shade + fill;
    // The cut front of the recording faces the viewer, away from the key: it gets a little of its own.
    if (uPiece > 0.5 && !top) light += 0.32 * max(dot(n, normalize(vec3(-0.45, 0.3, 0.85))), 0.0);
    float rim = pow(1.0 - max(dot(n, eye), 0.0), 3.0);
    float shine = pow(max(dot(n, normalize(uKey + eye)), 0.0), 38.0) * shade * wood * 0.16;
    vec3 c = base * light + vec3(0.62, 0.74, 1.0) * rim * 0.08 * cavity + shine;

    if (uPiece > 0.5 && uGold > 0.001) {
      float from = abs((s - uAt) / uShare - 0.5) * 2.0, front = uGold * 1.2;
      vec3 foil = uGoldInk * (room(reflect(-eye, n)) * mix(0.45, 1.0, shade) + 0.3 * light) * cavity * (1.0 - 0.6 * lines);
      c = mix(c, foil, smoothstep(front, front - 0.14, from));
      c += uGoldInk * exp(-pow((from - front + 0.05) / 0.04, 2.0)) * 1.2 * step(uGold, 0.995);
    }

    // Both profiles as lines: the grid's along the foot of the recording, the recording's on its cut front.
    if (vPart == 1 && uPiece > 0.5) {
      float up = vAt.z - (lv * RELIEF + uLift), px = max(fwidth(up), 0.008);
      c = mix(c, mix(vec3(1.0), uGoldInk * 1.5, uGold), (1.0 - smoothstep(px, px * 2.2, up)) * 0.95);
    }
    if (top && uPiece < 0.5) {
      float d = abs(vWorld.z - REC_DEEP * 0.5 - 0.02), px = max(fwidth(vWorld.z), 0.012);
      float beside = step(uAt, s) * step(s, uAt + uShare);
      c = mix(c, uBlue * 2.0, (1.0 - smoothstep(px, px * 2.2, d)) * beside * 0.95);
    }

    if (uPiece < 0.5) {
      float down = smoothstep(-FOOT * 0.9, -0.5, vAt.z);
      c *= top ? 1.0 : down * down;
      // The log goes on past both ends: it fades, it doesn't stop.
      c *= smoothstep(0.0, 0.09, s) * smoothstep(1.0, 0.91, s);
    }
    c *= smoothstep(0.0, uFoot, gl_FragCoord.y);
    c = c / (1.0 + 0.22 * c);
    colour = vec4(max(pow(clamp(c, 0.0, 1.0), vec3(1.0 / 2.2)), uNight), 1.0);
  }
`;
