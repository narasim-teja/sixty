/**
 * The trunk and the wedge, drawn by one pair of shaders. The relief of the cut is data: `uData` holds
 * the readings along the radius (red and green: what is shown, and what it is changing to), and every
 * ring line is a fixed number of seconds. The bark, the cracks and the grain are only wood.
 */
import { HEIGHT, SHAPE_GLSL } from "./shape.ts";

export const NOISE = /* glsl */ `
  float hash(vec3 p) {
    p = fract(p * 0.3183099 + vec3(0.71, 0.113, 0.419));
    p *= 17.0;
    return fract(p.x * p.y * p.z * (p.x + p.y + p.z));
  }
  float noise(vec3 x) {
    vec3 i = floor(x), f = fract(x);
    f = f * f * (3.0 - 2.0 * f);
    return mix(
      mix(mix(hash(i), hash(i + vec3(1, 0, 0)), f.x), mix(hash(i + vec3(0, 1, 0)), hash(i + vec3(1, 1, 0)), f.x), f.y),
      mix(mix(hash(i + vec3(0, 0, 1)), hash(i + vec3(1, 0, 1)), f.x), mix(hash(i + vec3(0, 1, 1)), hash(i + vec3(1, 1, 1)), f.x), f.y), f.z);
  }
`;

/** The bark's map: once around the trunk, and from a little above the cut to its foot. */
const BARK_MAP = /* glsl */ `
  const float TURN = 6.28318530718, BARK_TOP = 1.0, BARK_TALL = ${(-(HEIGHT + 1)).toFixed(1)};
`;
/** Furrows that run up the trunk, deep and broken, at an angle round it and a height. Out is positive. */
export const BARK = /* glsl */ `
  ${BARK_MAP}
  uniform sampler2D uBark;
  float furrows(float theta, float y) {
    return texture(uBark, vec2(theta / TURN, (y - BARK_TOP) / BARK_TALL)).r;
  }
`;

/** Draws that map, once: the furrows are many layers of noise, and every pixel of bark looks them up several times. */
export const BARK_VERTEX = /* glsl */ `
  out vec2 vAcross;
  void main() { vAcross = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }
`;
export const BARK_FRAGMENT = /* glsl */ `
  in vec2 vAcross;
  out vec4 map;
  ${BARK_MAP}
  ${NOISE}
  float furrows(float theta, float y) {
    vec3 p = vec3(sin(theta) * 5.6, y * 0.42, cos(theta) * 5.6);
    p.xz += 0.55 * (vec2(noise(p * 1.7 + 4.0), noise(p * 1.7 + 11.0)) - 0.5);
    float a = abs(noise(p * 1.5) * 2.0 - 1.0);
    float b = abs(noise(p * vec3(3.1, 2.3, 3.1) + 7.0) * 2.0 - 1.0);
    float plates = smoothstep(0.03, 0.42, a) * 0.72 + smoothstep(0.0, 0.5, b) * 0.28;
    float flakes = noise(p * vec3(6.0, 9.0, 6.0)) - 0.5;
    return 0.4 * (plates - 0.75) + 0.1 * flakes + 0.035 * (noise(p * vec3(19.0, 26.0, 19.0)) - 0.5);
  }
  void main() { map = vec4(furrows(vAcross.x * TURN, BARK_TOP + vAcross.y * BARK_TALL), 0.0, 0.0, 1.0); }
`;

const WOOD = /* glsl */ `
  uniform sampler2D uData;
  uniform float uMix;      // 0 shows the old readings, 1 the new; the change runs outward
  uniform float uGrow;     // 0 is a flat cut, 1 its full relief; it rises outward
  uniform float uRelief;   // scene units between a middling reading and the highest
  uniform float uPiece;    // 0 the trunk, 1 the wedge
  uniform float uTree;     // 1 is an ordinary tree with its yearly rings, 0 the grid; the change runs outward
  ${SHAPE_GLSL}
  ${BARK}
  ${NOISE}

  // How far along the recording a radius is, 0 to 1.
  float along(float r) { return (r - INNER) / (OUTER - INNER); }
  float turned(float t) { return smoothstep(0.0, 1.0, uMix * 1.4 - 0.4 * t); }

  // How much of a tree is left at a share of the radius.
  float treeAt(float t) { return smoothstep(0.0, 1.0, uTree * 1.5 - 0.5 * (1.0 - t)); }

  // The reading at a radius, about -1 to 1; level in the pith and the bark.
  float reading(float r) {
    float t = along(r);
    vec2 d = texture(uData, vec2(clamp(t, 0.0, 1.0), 0.5)).rg;
    float grown = smoothstep(0.0, 1.0, uGrow * 1.6 - 0.6 * t);
    return mix(d.r, d.g, turned(t)) * grown * smoothstep(0.0, 0.03, t) * smoothstep(1.0, 0.985, t) * mix(1.0, 0.1, treeAt(t));
  }

  float inBark(float r) { return smoothstep(0.915, 0.935, r); }

  // The height of the cut: the readings, the pith's dimple, and the bark's broken edge.
  float cutHeight(float r, float theta) {
    float h = reading(r) * uRelief;
    h -= 0.16 * exp(-pow(r / 0.035, 2.0));
    vec2 p = place(r, theta);
    h += 0.018 * (noise(vec3(p * 2.2, 1.0)) - 0.5);
    if (r < 0.9) return h;
    return mix(h, -0.16 + 0.34 * (noise(vec3(p * 2.6, 3.0)) - 0.5), inBark(r)) - 0.1 * smoothstep(0.02, 0.0, abs(r - 0.925));
  }

  // A point of the outside, with its furrows; the cut's rim uses it too, so the two meet.
  vec3 barkPoint(float theta, float y) {
    vec2 p = place(1.0, theta);
    return vec3(p.x, y, p.y) + vec3(sin(theta), 0.0, cos(theta)) * furrows(theta, y);
  }
  vec3 cutPoint(float r, float theta) {
    vec2 p = place(r, theta);
    float y = cutHeight(r, theta);
    if (r > 0.94) p += vec2(sin(theta), cos(theta)) * furrows(theta, y) * smoothstep(0.94, 1.0, r);
    return vec3(p.x, y, p.y);
  }
  vec3 floorPoint(float r, float theta) {
    vec2 p = place(r, theta);
    if (r > 0.94) p += vec2(sin(theta), cos(theta)) * furrows(theta, -NOTCH) * smoothstep(0.94, 1.0, r);
    return vec3(p.x, -NOTCH + 0.02 * (noise(vec3(p * 2.2, 5.0)) - 0.5), p.y);
  }
`;

export const VERTEX = /* glsl */ `
  in float part;
  uniform mat4 uLight; // world to the light's 0..1 depth map
  out vec3 vAt;        // r, theta, height
  out vec3 vWorld;
  out vec3 vInLight;
  flat out int vPart;
  ${WOOD}
  void main() {
    float r = position.x, theta = position.y, v = position.z;
    int kind = int(part + 0.5);
    float bottom = uPiece > 0.5 ? -NOTCH : -HEIGHT;
    vec3 p;
    if (kind == 0) p = cutPoint(r, theta);
    else if (kind == 1) { p = cutPoint(r, theta); p.y = mix(p.y, -NOTCH, v); }
    else if (kind == 2) {
      float rim = uPiece < 0.5 && abs(theta) < GAP - 0.001 ? -NOTCH : cutHeight(1.0, theta);
      p = barkPoint(theta, mix(rim, bottom, v));
    }
    else p = floorPoint(r, theta);
    vAt = vec3(r, theta, p.y);
    vPart = kind;
    vec4 world = modelMatrix * vec4(p, 1.0);
    vWorld = world.xyz;
    vInLight = (uLight * world).xyz;
    gl_Position = projectionMatrix * viewMatrix * world;
  }
`;

/** For the light's depth map: only depth is kept. */
export const SHADOW_FRAGMENT = /* glsl */ `
  void main() {}
`;

export const FRAGMENT = /* glsl */ `
  precision highp sampler2D;
  in vec3 vAt;
  in vec3 vWorld;
  in vec3 vInLight;
  flat in int vPart;
  out vec4 colour;

  uniform mat4 uTurn;        // the piece's own rotation, for its normals
  uniform sampler2D uShadow;
  uniform vec3 uKey;         // towards the key light
  uniform vec3 uNight, uBone, uBlue, uGoldInk;
  uniform vec2 uLines;       // ring lines across the radius: for the old readings, and for the new
  uniform float uGold;       // 0 to 1: how far out the gold has spread
  uniform float uOwn;        // 0 the wedge is a slice of the trunk, 1 it is a recording
  uniform float uDim;        // 0 lit, 1 a wedge that does not fit
  uniform float uFill;       // 0 to 1: how far out the wedge is lit, while it uploads
  uniform float uNeedle;     // the radius being read
  uniform float uTouched;    // 0 to 1: how strongly the needle shows
  uniform float uInvite;     // 0 to 1: the notch asks for a recording
  uniform float uTime;
  uniform float uFoot;       // device pixels over which the picture fades out at its bottom edge
  ${WOOD}

  float ringLines(float r, float count) {
    float s = along(r) * count;
    float w = fwidth(s);
    float d = abs(fract(s + 0.5) - 0.5);
    // Where lines are closer than pixels can show, they even out instead of shimmering.
    return (1.0 - smoothstep(w * 0.6, w * 1.7, d)) * smoothstep(0.55, 0.22, w);
  }

  // Drying cracks: a few long ones out of the pith. 1 in the crack.
  float cracks(float r, float theta) {
    float c = 0.0;
    for (int i = 0; i < 5; i++) {
      float k = float(i);
      float at = 0.95 + k * 1.13 + 0.25 * sin(k * 7.3);
      // Most of the cut is nowhere near a crack: don't work out where one wanders.
      if (abs(theta - at) * r > 0.09) continue;
      float reach = 0.42 + 0.4 * fract(sin(k * 91.7) * 43.7);
      float d = abs(theta - at - 0.09 * (noise(vec3(r * 11.0, k * 9.0, 0.5)) - 0.5) - 0.02 * (noise(vec3(r * 60.0, k * 5.0, 8.0)) - 0.5)) * r;
      float wide = 0.0042 * smoothstep(reach, reach * 0.35, r) * smoothstep(0.02, 0.1, r);
      c = max(c, 1.0 - smoothstep(wide * 0.35, wide + 0.0004, d));
    }
    return c;
  }

  // The finest relief, only for the light to catch: saw marks and grain.
  float grain(vec3 p, float r) {
    return 0.004 * noise(vec3(p.x * 1.1 + p.z * 9.0, 0.0, p.z * 0.4)) + 0.003 * noise(vec3(p.xz * 26.0, 2.0)) * (1.0 - inBark(r))
      + 0.03 * treeAt(along(r)) * fract(years(along(r))) * (1.0 - inBark(r));
  }

  vec3 normalAt(float r, float theta, float y) {
    if (vPart == 0 || vPart == 3) {
      float er = 0.0011, et = 0.0016 / max(r, 0.08);
      vec3 o = vPart == 0 ? cutPoint(r, theta) : floorPoint(r, theta);
      vec3 a = vPart == 0 ? cutPoint(r + er, theta) : floorPoint(r + er, theta);
      vec3 b = vPart == 0 ? cutPoint(r, theta + et) : floorPoint(r, theta + et);
      // Foil is burnished: it covers the grain.
      float rough = 1.0 - 0.85 * uPiece * uGold;
      o.y += rough * grain(o, r); a.y += rough * grain(a, r); b.y += rough * grain(b, r);
      return normalize(cross(a - o, b - o));
    }
    if (vPart == 2) {
      vec3 o = barkPoint(theta, y), a = barkPoint(theta + 0.003, y), b = barkPoint(theta, y + 0.015);
      return normalize(cross(a - o, b - o));
    }
    // A cut face: flat, with the grain running down it.
    vec2 d = normalize(place(0.9, theta) - place(0.1, theta));
    float side = (theta > 0.0 && theta < 3.14159 ? -1.0 : 1.0) * (uPiece > 0.5 ? -1.0 : 1.0);
    vec3 n = vec3(d.y, 0.0, -d.x) * side;
    float e = noise(vec3(r * 190.0, y * 1.1, 3.0)) - noise(vec3(r * 190.0 + 0.6, y * 1.1, 3.0));
    return normalize(n + vec3(d.x, 0.0, d.y) * e * 0.35);
  }

  // Share of the key light that arrives: twelve looks at its depth map, spread and turned per pixel.
  float lit(vec3 n) {
    float slope = 1.0 - max(dot(n, uKey), 0.0);
    float bias = 0.0016 + 0.005 * slope;
    float turn = 6.2832 * fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715))));
    float sum = 0.0;
    for (int i = 0; i < 12; i++) {
      float k = (float(i) + 0.5) / 12.0;
      float a = turn + float(i) * 2.39996;
      vec2 at = vInLight.xy + vec2(cos(a), sin(a)) * sqrt(k) * 0.0065;
      sum += step(vInLight.z - bias, texture(uShadow, at).r);
    }
    return sum / 12.0;
  }

  // What polished metal sees: a dark room with a broad soft box, a strip light and a warm floor.
  vec3 room(vec3 d) {
    float box = smoothstep(0.55, 0.95, dot(d, uKey));
    float strip = smoothstep(0.16, 0.0, abs(d.y - 0.42 + 0.25 * d.x)) * smoothstep(-0.2, 0.6, -d.z + 0.3);
    float above = smoothstep(-0.1, 1.0, d.y);
    return vec3(0.05) + vec3(1.0, 0.97, 0.92) * (2.1 * box + 0.75 * strip) + 0.34 * above;
  }

  void main() {
    float r = vAt.x, theta = vAt.y, y = vAt.z;
    float t = along(r);
    vec3 local = normalAt(r, theta, y);
    vec3 n = normalize(mat3(uTurn) * local);
    vec3 eye = normalize(cameraPosition - vWorld);
    bool onCut = vPart == 0, onFloor = vPart == 3, onFace = vPart == 1;
    float bark = vPart == 2 ? 1.0 : inBark(r);
    float wood = 1.0 - bark;
    float level = reading(r);
    float inData = step(0.0, t) * step(t, 1.0);
    float m = turned(t);
    float lines = mix(ringLines(r, uLines.x), ringLines(r, uLines.y), m) * inData;
    float tree = treeAt(clamp(t, 0.0, 1.0)) * wood;
    lines *= 1.0 - tree;

    // Albedo: pale wood, darker in the low rings; the grid's valleys take the grid's blue.
    float low = smoothstep(0.35, -0.9, level) * (1.0 - tree);
    float ofGrid = uPiece > 0.5 ? 1.0 - uOwn : 1.0;
    vec3 base = uBone * mix(1.0, 0.5, low);
    base = mix(base, uBone * 0.34, smoothstep(0.05, 0.0, r) * 0.7);
    base *= 0.9 + 0.2 * noise(vec3(sin(theta) * 60.0, r * 9.0, cos(theta) * 60.0));
    if (!onFloor) base = mix(base, uBlue * 0.8, 0.82 * low * inData * ofGrid);
    // A tree's year is pale in spring and darkens until it stops; its heart is darker than its edge.
    float year = years(t);
    float late = smoothstep(0.25, 1.0, fract(year)) * smoothstep(0.7, 0.25, fwidth(year));
    base *= 1.0 - tree * inData * 0.82 * late;
    base *= mix(1.0, 0.66, tree * smoothstep(0.6, 0.42, t));
    if (onFloor) base = uBone * 0.5;
    float furrow = bark > 0.0 ? furrows(theta, y) : 0.0;
    base = mix(base, uBone * mix(0.1, 0.36, smoothstep(-0.32, 0.12, furrow)), bark);
    if (onCut || onFace) base *= 1.0 - 0.8 * lines * wood;
    float crack = onCut && uPiece < 0.5 ? cracks(r, theta) * wood : 0.0;
    base *= 1.0 - 0.93 * crack;

    // Light: one hard key, a breath of fill, a cool edge from behind. Squaring the key deepens the folds.
    float key = max(dot(n, uKey), 0.0);
    float shade = lit(n);
    float cavity = onCut ? clamp(1.0 + 1.5 * (level - 0.5 * (reading(r - 0.035) + reading(r + 0.035))), 0.35, 1.25) : 1.0;
    if (vPart == 2) cavity = smoothstep(-0.36, 0.06, furrow);
    float fill = (0.035 + 0.06 * (0.5 + 0.5 * n.y)) * cavity;
    vec3 light = vec3(1.0, 0.975, 0.94) * 1.75 * mix(key, key * key, 0.6) * shade + fill;
    // The wedge hovers in the trunk's own shadow, so it gets a light of its own, from where the viewer is.
    light += vec3(0.9, 0.95, 1.0) * uPiece * uOwn * 0.75 * pow(max(dot(n, normalize(vec3(-0.75, 0.5, 0.35))), 0.0), 2.0);
    float edge = pow(1.0 - max(dot(n, eye), 0.0), 3.0);
    vec3 half_ = normalize(uKey + eye);
    float shine = pow(max(dot(n, half_), 0.0), 38.0) * shade * wood * 0.16;
    vec3 c = base * light + vec3(0.62, 0.74, 1.0) * edge * 0.1 * cavity + shine;

    // Gold foil, spreading outward from the pith.
    float front = uGold * 1.25;
    float gilt = smoothstep(front, front - 0.12, r) * step(0.001, uGold) * (vPart == 2 ? 0.0 : 1.0) * wood;
    if (uPiece > 0.5 && gilt > 0.0) {
      vec3 mirror = room(reflect(-eye, n));
      vec3 foil = uGoldInk * (mirror * mix(0.45, 1.0, shade) * 0.95 + 0.22 * light) * cavity * (1.0 - 0.6 * lines);
      c = mix(c, foil, gilt);
    }
    // The wave that carries it crosses both pieces, so they become one.
    float wave = uGold > 0.0 && uGold < 1.0 ? exp(-pow((r - front + 0.04) / 0.035, 2.0)) : 0.0;
    c += uGoldInk * wave * 1.3 * wood * (onCut || onFace ? 1.0 : 0.0);

    // The readings as a line, where the cut faces and the cut meet: the same graph as on paper.
    if (onFace) {
      float below = cutHeight(r, theta) - y;
      float w = max(fwidth(below), 0.012);
      float line = (1.0 - smoothstep(w, w * 2.2, below)) * inData;
      c = mix(c, mix(uBlue * 1.9, mix(vec3(1.0), uGoldInk * 1.6, uGold), uPiece * uOwn), line * 0.95 * (1.0 - tree));
    }

    // The floor of the notch, waiting: a dashed outline of what is missing.
    if (onFloor) {
      float side = (GAP - abs(theta)) * r * RADIUS, end = (0.92 - r) * RADIUS;
      float d = abs(min(side, end) - 0.2);
      float w = max(fwidth(d), 0.02);
      float dash = smoothstep(0.42, 0.5, abs(fract((side < end ? r * RADIUS : theta * RADIUS) * 1.9 - uTime * 0.12) - 0.5) * 2.0);
      float outline = (1.0 - smoothstep(w, w * 2.0, d)) * dash * step(0.2, r);
      c += uBone * outline * uInvite * 0.9 + uBlue * uInvite * 0.16 * smoothstep(0.0, 0.9, r) * (0.75 + 0.25 * sin(uTime * 1.6));
    }

    if (uPiece > 0.5) {
      c *= mix(0.42, 1.0, smoothstep(uFill + 0.02, uFill - 0.02, t)) * mix(1.0, 0.5, uDim);
      float at = exp(-pow((t - uFill) / 0.008, 2.0)) * step(0.001, uFill) * step(uFill, 0.999);
      c += vec3(0.8, 0.88, 1.0) * at * wood;
    }

    // The needle: the ring being read, lit.
    float nd = abs(r - uNeedle), nw = max(fwidth(r), 0.0012);
    float needle = (1.0 - smoothstep(nw * 0.8, nw * 2.0, nd)) + 0.35 * exp(-pow(nd / 0.012, 2.0));
    if (onCut || onFace) c += mix(vec3(1.0), uGoldInk * 1.4, uGold * uPiece) * needle * uTouched * wood;

    // The trunk goes down into the dark.
    float depth = smoothstep(-HEIGHT * 0.94, -NOTCH * 0.55, y);
    if (uPiece < 0.5) c *= depth * depth;

    c *= smoothstep(0.0, uFoot, gl_FragCoord.y);

    c = c / (1.0 + 0.22 * c);
    c = pow(clamp(c, 0.0, 1.0), vec3(1.0 / 2.2));
    colour = vec4(max(c, uNight), 1.0);
  }
`;
