/** Offline tool, not part of the game. A small 3D fluid solver on the GPU (MacCormack advection, vorticity confinement, combustion, pressure projection)
 *  that bakes the flipbooks in public/assets/vfx: flames, smoke with light from six sides, bursts. Driven by dev/vfx.bake.mjs. */

export interface Recipe {
  /** grid cells */ n: [number, number, number];
  /** output frame size in pixels and number of frames */ out: [number, number]; frames: number;
  /** frames simulated before recording starts, substeps per frame, seconds per frame */ warm: number; sub: number; dt: number;
  /** crossfade this many frames so that the sequence loops */ loop: number;
  mode: 'fire' | 'smoke';
  /** WGSL statements that edit `v` (velocity, cells/s) and `s` (x heat, y density, z reserve, w age) for the cell at `q` (cells) with time `P.t` */ source: string;
  buoyHeat: number; buoyDens: number; confine: number; turb: number; turbFreq: number; cool: number; coolPow: number; densDecay: number; drag: number; expand: number; iters: number;
  /** optical thickness of density */ sigma: number;
  /** view window in cells: x0, y0, x1, y1 */ view: [number, number, number, number];
  floor: boolean; seed: number;
}

const COMMON = /* wgsl */`
struct U { n: vec3f, dt: f32, t: f32, frame: f32, seed: f32, buoyHeat: f32, buoyDens: f32, confine: f32, turb: f32, turbFreq: f32,
  cool: f32, coolPow: f32, densDecay: f32, drag: f32, expand: f32, sigma: f32, floorOn: f32, outW: f32, view: vec4f, outH: f32, a0: f32, a1: f32, a2: f32, a3: f32, pad: vec3f };
@group(0) @binding(0) var<uniform> P: U;
fn hash3(p: vec3f) -> vec3f { var q = vec3f(dot(p, vec3f(127.1, 311.7, 74.7)), dot(p, vec3f(269.5, 183.3, 246.1)), dot(p, vec3f(113.5, 271.9, 124.6))); return -1.0 + 2.0 * fract(sin(q) * 43758.5453); }
fn gnoise(p: vec3f) -> f32 { let i = floor(p); let f = fract(p); let u = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
  return mix(mix(mix(dot(hash3(i), f), dot(hash3(i + vec3f(1,0,0)), f - vec3f(1,0,0)), u.x), mix(dot(hash3(i + vec3f(0,1,0)), f - vec3f(0,1,0)), dot(hash3(i + vec3f(1,1,0)), f - vec3f(1,1,0)), u.x), u.y),
    mix(mix(dot(hash3(i + vec3f(0,0,1)), f - vec3f(0,0,1)), dot(hash3(i + vec3f(1,0,1)), f - vec3f(1,0,1)), u.x), mix(dot(hash3(i + vec3f(0,1,1)), f - vec3f(0,1,1)), dot(hash3(i + vec3f(1,1,1)), f - vec3f(1,1,1)), u.x), u.y), u.z); }
fn fbm(p0: vec3f) -> f32 { var p = p0; var a = 0.5; var r = 0.0; for (var i = 0; i < 4; i++) { r += a * gnoise(p); p = p * 2.03 + vec3f(17.3, 5.1, 9.7); a *= 0.5; } return r; }
fn vnoise(p: vec3f) -> vec3f { return vec3f(gnoise(p), gnoise(p + vec3f(31.4, 11.9, 5.2)), gnoise(p + vec3f(7.7, 53.1, 19.3))); }
fn curlNoise(p: vec3f) -> vec3f { let e = 0.1; let dx = vec3f(e,0,0); let dy = vec3f(0,e,0); let dz = vec3f(0,0,e);
  let x0 = vnoise(p - dx); let x1 = vnoise(p + dx); let y0 = vnoise(p - dy); let y1 = vnoise(p + dy); let z0 = vnoise(p - dz); let z1 = vnoise(p + dz);
  return vec3f(y1.z - y0.z - z1.y + z0.y, z1.x - z0.x - x1.z + x0.z, x1.y - x0.y - y1.x + y0.x) / (2.0 * e); }
`;
const WG = '@compute @workgroup_size(4, 4, 4)';

const ADVECT1 = COMMON + /* wgsl */`
@group(0) @binding(1) var smp: sampler; @group(0) @binding(2) var vel: texture_3d<f32>; @group(0) @binding(3) var src: texture_3d<f32>; @group(0) @binding(4) var dst: texture_storage_3d<rgba16float, write>;
fn V(x: vec3f) -> vec3f { return textureSampleLevel(vel, smp, x / P.n, 0.0).xyz; }
${WG} fn main(@builtin(global_invocation_id) id: vec3u) { if (any(vec3f(id) >= P.n)) { return; } let x = vec3f(id) + 0.5; let m = x - V(x) * P.dt * 0.5; let b = x - V(m) * P.dt; textureStore(dst, id, textureSampleLevel(src, smp, b / P.n, 0.0)); }`;

const ADVECT2 = COMMON + /* wgsl */`
@group(0) @binding(1) var smp: sampler; @group(0) @binding(2) var vel: texture_3d<f32>; @group(0) @binding(3) var src: texture_3d<f32>; @group(0) @binding(4) var dst: texture_storage_3d<rgba16float, write>; @group(0) @binding(5) var hat: texture_3d<f32>;
fn V(x: vec3f) -> vec3f { return textureSampleLevel(vel, smp, x / P.n, 0.0).xyz; }
${WG} fn main(@builtin(global_invocation_id) id: vec3u) { if (any(vec3f(id) >= P.n)) { return; }
  let x = vec3f(id) + 0.5; let m = x - V(x) * P.dt * 0.5; let b = x - V(m) * P.dt; let mf = x + V(x) * P.dt * 0.5; let f = x + V(mf) * P.dt;
  let h = textureLoad(hat, id, 0); let rev = textureSampleLevel(hat, smp, f / P.n, 0.0); let o = textureLoad(src, id, 0); var r = h + P.a3 * (o - rev);
  let g = vec3i(floor(b - 0.5)); let hi = vec3i(P.n) - 1; var lo4 = vec4f(1e9); var hi4 = vec4f(-1e9);
  for (var k = 0; k < 8; k++) { let c = clamp(g + vec3i(k & 1, (k >> 1) & 1, (k >> 2) & 1), vec3i(0), hi); let s = textureLoad(src, c, 0); lo4 = min(lo4, s); hi4 = max(hi4, s); }
  r = clamp(r, lo4, hi4); if (any(b < vec3f(0.0)) || any(b > P.n)) { r = h; } textureStore(dst, id, r); }`;

const CURL = COMMON + /* wgsl */`
@group(0) @binding(1) var vel: texture_3d<f32>; @group(0) @binding(2) var dst: texture_storage_3d<rgba16float, write>;
fn V(i: vec3i) -> vec3f { return textureLoad(vel, clamp(i, vec3i(0), vec3i(P.n) - 1), 0).xyz; }
${WG} fn main(@builtin(global_invocation_id) id: vec3u) { if (any(vec3f(id) >= P.n)) { return; } let i = vec3i(id); let X = vec3i(1,0,0); let Y = vec3i(0,1,0); let Z = vec3i(0,0,1);
  let c = 0.5 * vec3f(V(i+Y).z - V(i-Y).z - V(i+Z).y + V(i-Z).y, V(i+Z).x - V(i-Z).x - V(i+X).z + V(i-X).z, V(i+X).y - V(i-X).y - V(i+Y).x + V(i-Y).x); textureStore(dst, id, vec4f(c, length(c))); }`;

const forces = (source: string) => COMMON + /* wgsl */`
@group(0) @binding(1) var vel: texture_3d<f32>; @group(0) @binding(2) var scl: texture_3d<f32>; @group(0) @binding(3) var crl: texture_3d<f32>;
@group(0) @binding(4) var vout: texture_storage_3d<rgba16float, write>; @group(0) @binding(5) var sout: texture_storage_3d<rgba16float, write>;
fn C(i: vec3i) -> f32 { return textureLoad(crl, clamp(i, vec3i(0), vec3i(P.n) - 1), 0).w; }
${WG} fn main(@builtin(global_invocation_id) id: vec3u) { if (any(vec3f(id) >= P.n)) { return; }
  let i = vec3i(id); let q = vec3f(id) + 0.5; var v = textureLoad(vel, id, 0).xyz; var s = textureLoad(scl, id, 0); let w = textureLoad(crl, id, 0).xyz; let X = vec3i(1,0,0); let Y = vec3i(0,1,0); let Z = vec3i(0,0,1);
  let g = vec3f(C(i+X) - C(i-X), C(i+Y) - C(i-Y), C(i+Z) - C(i-Z)); let nrm = g / (length(g) + 1e-4); v += cross(nrm, w) * P.confine * P.dt;
  let m = clamp(max(s.x, s.y), 0.0, 1.0); if (P.turb > 0.0 && m > 0.01) { v += curlNoise(q * P.turbFreq + vec3f(P.seed, -P.t * 1.7, P.seed * 0.37)) * P.turb * m * P.dt; }
  v.y += (P.buoyHeat * s.x - P.buoyDens * s.y) * P.dt; v *= exp(-P.drag * P.dt);
  let burn = P.cool * pow(max(s.x, 0.0), P.coolPow) * P.dt; s.x = max(0.0, s.x - burn - 0.02 * P.dt); s.y *= exp(-P.densDecay * P.dt); s.w += P.dt;
  { ${source} }
  let edge = min(min(min(q.x, P.n.x - q.x), min(q.z, P.n.z - q.z)), P.n.y - q.y); let k = smoothstep(0.0, 6.0, edge); s = vec4f(s.xyz * k, s.w); if (P.floorOn > 0.5 && q.y < 1.5) { v.y = max(v.y, 0.0); }
  textureStore(vout, id, vec4f(clamp(v, vec3f(-4000.0), vec3f(4000.0)), 0.0)); textureStore(sout, id, s); }`;

const DIVERGE = COMMON + /* wgsl */`
@group(0) @binding(1) var vel: texture_3d<f32>; @group(0) @binding(2) var scl: texture_3d<f32>; @group(0) @binding(3) var dst: texture_storage_3d<r32float, write>;
fn V(i: vec3i) -> vec3f { return textureLoad(vel, clamp(i, vec3i(0), vec3i(P.n) - 1), 0).xyz; }
${WG} fn main(@builtin(global_invocation_id) id: vec3u) { if (any(vec3f(id) >= P.n)) { return; } let i = vec3i(id); var yb = V(i - vec3i(0,1,0)).y; if (P.floorOn > 0.5 && i.y == 0) { yb = -V(i).y; }
  let d = 0.5 * (V(i + vec3i(1,0,0)).x - V(i - vec3i(1,0,0)).x + V(i + vec3i(0,1,0)).y - yb + V(i + vec3i(0,0,1)).z - V(i - vec3i(0,0,1)).z); let s = textureLoad(scl, id, 0); textureStore(dst, id, vec4f(d - P.expand * s.x * s.x, 0.0, 0.0, 0.0)); }`;

const JACOBI = COMMON + /* wgsl */`
@group(0) @binding(1) var prs: texture_3d<f32>; @group(0) @binding(2) var dv: texture_3d<f32>; @group(0) @binding(3) var dst: texture_storage_3d<r32float, write>;
fn F(i: vec3i) -> f32 { let n = vec3i(P.n); if (i.x < 0 || i.z < 0 || i.x >= n.x || i.z >= n.z || i.y >= n.y) { return 0.0; } if (i.y < 0) { if (P.floorOn > 0.5) { return textureLoad(prs, vec3i(i.x, 0, i.z), 0).x; } return 0.0; } return textureLoad(prs, i, 0).x; }
${WG} fn main(@builtin(global_invocation_id) id: vec3u) { if (any(vec3f(id) >= P.n)) { return; } let i = vec3i(id);
  let r = (F(i + vec3i(1,0,0)) + F(i - vec3i(1,0,0)) + F(i + vec3i(0,1,0)) + F(i - vec3i(0,1,0)) + F(i + vec3i(0,0,1)) + F(i - vec3i(0,0,1)) - textureLoad(dv, id, 0).x) / 6.0; textureStore(dst, id, vec4f(r, 0.0, 0.0, 0.0)); }`;

const PROJECT = COMMON + /* wgsl */`
@group(0) @binding(1) var vel: texture_3d<f32>; @group(0) @binding(2) var prs: texture_3d<f32>; @group(0) @binding(3) var dst: texture_storage_3d<rgba16float, write>;
fn F(i: vec3i) -> f32 { let n = vec3i(P.n); if (i.x < 0 || i.z < 0 || i.x >= n.x || i.z >= n.z || i.y >= n.y) { return 0.0; } if (i.y < 0) { if (P.floorOn > 0.5) { return textureLoad(prs, vec3i(i.x, 0, i.z), 0).x; } return 0.0; } return textureLoad(prs, i, 0).x; }
${WG} fn main(@builtin(global_invocation_id) id: vec3u) { if (any(vec3f(id) >= P.n)) { return; } let i = vec3i(id);
  let g = 0.5 * vec3f(F(i + vec3i(1,0,0)) - F(i - vec3i(1,0,0)), F(i + vec3i(0,1,0)) - F(i - vec3i(0,1,0)), F(i + vec3i(0,0,1)) - F(i - vec3i(0,0,1))); textureStore(dst, id, vec4f(textureLoad(vel, id, 0).xyz - g, 0.0)); }`;

/** transmittance towards the lights on the six sides, one axis per dispatch */
const LIGHT = COMMON + /* wgsl */`
@group(0) @binding(1) var smp: sampler; @group(0) @binding(2) var scl: texture_3d<f32>; @group(0) @binding(3) var tA: texture_storage_3d<rgba16float, write>; @group(0) @binding(4) var tB: texture_storage_3d<rgba16float, write>;
fn od(x: vec3f, d: vec3f) -> f32 { var a = 0.0; var st = 1.5; var p = x + d * 1.0; for (var k = 0; k < 26; k++) { p += d * st; if (any(p < vec3f(0.0)) || any(p > P.n)) { break; } a += textureSampleLevel(scl, smp, p / P.n, 0.0).y * st; st *= 1.09; } return exp(-a * P.sigma * 0.55) * 0.8 + exp(-a * P.sigma * 0.14) * 0.2; }
${WG} fn main(@builtin(global_invocation_id) id: vec3u) { if (any(vec3f(id) >= P.n)) { return; } let x = vec3f(id) + 0.5; if (textureLoad(scl, id, 0).y < 0.002) { textureStore(tA, id, vec4f(1.0)); textureStore(tB, id, vec4f(1.0)); return; }
  textureStore(tA, id, vec4f(od(x, vec3f(1,0,0)), od(x, vec3f(-1,0,0)), od(x, vec3f(0,1,0)), od(x, vec3f(0,-1,0)))); textureStore(tB, id, vec4f(od(x, vec3f(0,0,1)), od(x, vec3f(0,0,-1)), 0.0, 0.0)); }`;

/** orthographic view from +z. out: 3 x vec4 per pixel */
const RENDER = COMMON + /* wgsl */`
@group(0) @binding(1) var smp: sampler; @group(0) @binding(2) var vel: texture_3d<f32>; @group(0) @binding(3) var scl: texture_3d<f32>; @group(0) @binding(4) var tA: texture_3d<f32>; @group(0) @binding(5) var tB: texture_3d<f32>; @group(0) @binding(6) var<storage, read_write> o: array<vec4f>;
@compute @workgroup_size(8, 8, 1) fn main(@builtin(global_invocation_id) id: vec3u) { let W = u32(P.outW); let H = u32(P.outH); if (id.x >= W || id.y >= H) { return; }
  var acc = array<vec4f, 3>(vec4f(0.0), vec4f(0.0), vec4f(0.0)); let ss = 2; for (var sy = 0; sy < ss; sy++) { for (var sx = 0; sx < ss; sx++) {
  let uv = (vec2f(id.xy) + (vec2f(f32(sx), f32(sy)) + 0.5) / f32(ss)) / vec2f(P.outW, P.outH); let xy = vec2f(mix(P.view.x, P.view.z, uv.x), mix(P.view.w, P.view.y, uv.y));
  var T = 1.0; var A = vec4f(0.0); var B = vec2f(0.0); var em = 0.0; var et = 0.0; var mv = vec2f(0.0); var mw = 0.0; let st = 0.75; let N = i32(P.n.z / st);
  for (var k = 0; k < N; k++) { let p = vec3f(xy, P.n.z - (f32(k) + 0.5) * st) / P.n; let s = textureSampleLevel(scl, smp, p, 0.0);
    let e = smoothstep(P.a0, P.a1, s.x) * (1.0 - P.a2 * smoothstep(0.75, 1.0, s.x)); if (e > 0.0) { em += e * st * T; et += e * st * s.x * T; }
    let d = max(s.y, 0.0) * P.sigma * st; if (d > 1e-5) { let a = 1.0 - exp(-d); A += T * a * textureSampleLevel(tA, smp, p, 0.0); B += T * a * textureSampleLevel(tB, smp, p, 0.0).xy; }
    let mm = T * (e + d); mv += mm * textureSampleLevel(vel, smp, p, 0.0).xy; mw += mm; if (d > 1e-5) { T *= exp(-d); } }
  acc[0] += A; acc[1] += vec4f(B, 1.0 - T, em); acc[2] += vec4f(select(0.0, et / max(em, 1e-5), em > 1e-5), mv / max(mw, 1e-4), min(mw, 1.0)); } }
  let q = 1.0 / f32(ss * ss); let j = (id.y * W + id.x) * 3u; o[j] = acc[0] * q; o[j + 1u] = acc[1] * q; o[j + 2u] = acc[2] * q; }`;

const log = (s: string) => { document.getElementById('log')!.textContent += s + '\n'; console.log(s); };

async function bake(r: Recipe): Promise<{ w: number; h: number; frames: number; data: Float32Array[] }> {
  const ad = await navigator.gpu.requestAdapter({ powerPreference: 'high-performance' }); const L = ad!.limits;
  const dev = await ad!.requestDevice({ requiredLimits: { maxStorageBufferBindingSize: L.maxStorageBufferBindingSize, maxBufferSize: L.maxBufferSize, maxStorageTexturesPerShaderStage: L.maxStorageTexturesPerShaderStage } });
  dev.addEventListener('uncapturederror', e => log('GPU error: ' + (e as GPUUncapturedErrorEvent).error.message.slice(0, 900)));
  const [nx, ny, nz] = r.n, U = GPUTextureUsage, t3 = (format: GPUTextureFormat) => dev.createTexture({ size: [nx, ny, nz], dimension: '3d', format, usage: U.STORAGE_BINDING | U.TEXTURE_BINDING | U.COPY_SRC | U.COPY_DST });
  const v = [t3('rgba16float'), t3('rgba16float'), t3('rgba16float')], s = [t3('rgba16float'), t3('rgba16float'), t3('rgba16float')], p = [t3('r32float'), t3('r32float')], dv = t3('r32float'), crl = t3('rgba16float'), tA = t3('rgba16float'), tB = t3('rgba16float');
  const smp = dev.createSampler({ magFilter: 'linear', minFilter: 'linear', addressModeU: 'clamp-to-edge', addressModeV: 'clamp-to-edge', addressModeW: 'clamp-to-edge' });
  const ub = dev.createBuffer({ size: 144, usage: GPUBufferUsage.UNIFORM | GPUBufferUsage.COPY_DST }), [W, H] = r.out, ob = dev.createBuffer({ size: W * H * 48, usage: GPUBufferUsage.STORAGE | GPUBufferUsage.COPY_SRC });
  const pipe = async (code: string, unf: number[] = []) => { const m = dev.createShaderModule({ code }); const info = await m.getCompilationInfo(); for (const x of info.messages) if (x.type === 'error') { log(`WGSL ${x.lineNum}: ${x.message}\n${code.split('\n')[x.lineNum - 1]}`); throw new Error(x.message); }
    const entries: GPUBindGroupLayoutEntry[] = []; for (const [, b, decl] of code.matchAll(/@group\(0\) @binding\((\d+)\) var(?:<([^>]+)>)? \w+: [^;]+;/g)) void b, void decl;
    for (const mm of code.matchAll(/@group\(0\) @binding\((\d+)\) var(<[^>]+>)? (\w+): ([^;]+);/g)) { const binding = +mm[1], ty = mm[4], vis = GPUShaderStage.COMPUTE;
      if (mm[2]?.includes('uniform')) entries.push({ binding, visibility: vis, buffer: { type: 'uniform' } }); else if (mm[2]?.includes('storage')) entries.push({ binding, visibility: vis, buffer: { type: 'storage' } });
      else if (ty === 'sampler') entries.push({ binding, visibility: vis, sampler: { type: 'filtering' } }); else if (ty.startsWith('texture_storage')) entries.push({ binding, visibility: vis, storageTexture: { access: 'write-only', format: /<(\w+)/.exec(ty)![1] as GPUTextureFormat, viewDimension: '3d' } });
      else entries.push({ binding, visibility: vis, texture: { sampleType: unf.includes(binding) ? 'unfilterable-float' : 'float', viewDimension: '3d' } }); }
    const layout = dev.createBindGroupLayout({ entries }); return { p: await dev.createComputePipelineAsync({ layout: dev.createPipelineLayout({ bindGroupLayouts: [layout] }), compute: { module: m, entryPoint: 'main' } }), layout }; };
  const [pA1, pA2, pC, pF, pD, pJ, pP, pL, pR] = await Promise.all([pipe(ADVECT1), pipe(ADVECT2), pipe(CURL), pipe(forces(r.source)), pipe(DIVERGE), pipe(JACOBI, [1, 2]), pipe(PROJECT, [2]), pipe(LIGHT), pipe(RENDER)]);
  type Pi = Awaited<ReturnType<typeof pipe>>; const views = new Map<GPUTexture, GPUTextureView>(), vw = (t: GPUTexture) => { let x = views.get(t); if (!x) views.set(t, (x = t.createView())); return x; }; const cache = new Map<string, GPUBindGroup>(); let uid = 0; const ids = new WeakMap<object, number>(), idOf = (o: object) => { let i = ids.get(o); if (i === undefined) ids.set(o, (i = uid++)); return i; };
  const bg = (pi: Pi, res: (GPUTexture | GPUSampler | GPUBuffer)[]) => { const key = idOf(pi) + ':' + res.map(idOf).join(','); let g = cache.get(key); if (!g) cache.set(key, (g = dev.createBindGroup({ layout: pi.layout, entries: [ub as GPUTexture | GPUSampler | GPUBuffer, ...res].map((x, binding) => ({ binding, resource: x instanceof GPUTexture ? vw(x) : x instanceof GPUBuffer ? { buffer: x } : x })) }))); return g; };
  const run = (enc: GPUCommandEncoder, pi: Pi, res: (GPUTexture | GPUSampler | GPUBuffer)[], x = Math.ceil(nx / 4), y = Math.ceil(ny / 4), z = Math.ceil(nz / 4)) => { const c = enc.beginComputePass(); c.setPipeline(pi.p); c.setBindGroup(0, bg(pi, res)); c.dispatchWorkgroups(x, y, z); c.end(); };
  const e = r as unknown as Record<string, number>, u = new Float32Array(36), dt = r.dt / r.sub; let time = 0;
  const uni = (frame: number) => { u.set([nx, ny, nz, dt, time, frame, r.seed, r.buoyHeat, r.buoyDens, r.confine, r.turb, r.turbFreq, r.cool, r.coolPow, r.densDecay, r.drag, r.expand, r.sigma, r.floor ? 1 : 0, W, ...r.view, H, e.a0 ?? .08, e.a1 ?? .5, e.a2 ?? 0, e.a3 ?? .5]); dev.queue.writeBuffer(ub, 0, u); };
  const data: Float32Array[] = [], total = r.warm + r.frames + r.loop; const t0 = performance.now();
  for (let f = 0; f < total; f++) {
    for (let k = 0; k < r.sub; k++) { uni(f - r.warm); const enc = dev.createCommandEncoder();
      run(enc, pA1, [smp, v[0], v[0], v[2]]); run(enc, pA2, [smp, v[0], v[0], v[1], v[2]]); run(enc, pA1, [smp, v[0], s[0], s[2]]); run(enc, pA2, [smp, v[0], s[0], s[1], s[2]]);
      run(enc, pC, [v[1], crl]); run(enc, pF, [v[1], s[1], crl, v[2], s[0]]); run(enc, pD, [v[2], s[0], dv]); for (let i = 0; i < r.iters; i++) run(enc, pJ, [p[i & 1], dv, p[1 - (i & 1)]]);
      run(enc, pP, [v[2], p[r.iters & 1], v[0]]); if (r.iters & 1) p.reverse(); dev.queue.submit([enc.finish()]); time += dt; }
    if (f >= r.warm) { uni(f - r.warm); const enc = dev.createCommandEncoder(); run(enc, pL, [smp, s[0], tA, tB]); run(enc, pR, [smp, v[0], s[0], tA, tB, ob], Math.ceil(W / 8), Math.ceil(H / 8), 1);
      const rb = dev.createBuffer({ size: W * H * 48, usage: GPUBufferUsage.COPY_DST | GPUBufferUsage.MAP_READ }); enc.copyBufferToBuffer(ob, 0, rb, 0, W * H * 48); dev.queue.submit([enc.finish()]); await rb.mapAsync(GPUMapMode.READ); data.push(new Float32Array(rb.getMappedRange().slice(0))); rb.destroy(); }
    else if (f % 4 === 0) await dev.queue.onSubmittedWorkDone();
    if (f % 16 === 0) log(`frame ${f}/${total} ${((performance.now() - t0) / 1000).toFixed(1)}s`);
  }
  if (r.loop) { const K = r.loop, F = r.frames; for (let i = 0; i < K; i++) { const w = i / K, a = data[F + i], b = data[i]; for (let j = 0; j < b.length; j++) b[j] = a[j] * (1 - w) + b[j] * w; } data.length = F; }
  dev.destroy(); return { w: W, h: H, frames: r.frames, data };
}

const b64 = (a: Uint8Array) => { let s = ''; for (let i = 0; i < a.length; i += 32768) s += String.fromCharCode(...a.subarray(i, i + 32768)); return btoa(s); };
/** Runs a recipe and returns atlases (rows of frames, top left first) as raw RGB bytes. channels: per atlas three entries [index, scale, bias, gamma] */
(window as any).__bake = async (r: Recipe, cols: number, atlases: [number, number, number, number][][]) => {
  const res = await bake(r), rows = Math.ceil(res.frames / cols), AW = cols * res.w, AH = rows * res.h; const stats: number[][] = [];
  for (let c = 0; c < 12; c++) { let mn = 1e9, mx = -1e9, sum = 0; const all: number[] = []; for (const d of res.data) for (let i = c; i < d.length; i += 12 * 7) { const x = d[i]; mn = Math.min(mn, x); mx = Math.max(mx, x); sum += x; all.push(x); } all.sort((a, b) => a - b); stats.push([mn, mx, sum / all.length, all[Math.floor(all.length * .99)], all[Math.floor(all.length * .999)]]); }
  const out = atlases.map(chs => { const px = new Uint8Array(AW * AH * 3); for (let f = 0; f < res.frames; f++) { const ox = (f % cols) * res.w, oy = Math.floor(f / cols) * res.h, d = res.data[f];
    for (let y = 0; y < res.h; y++) for (let x = 0; x < res.w; x++) for (let c = 0; c < 3; c++) { const [i, sc, bi, ga] = chs[c]; if (i < 0) continue; let q = d[(y * res.w + x) * 12 + i] * sc + bi; q = ga === 1 ? q : Math.sign(q) * Math.pow(Math.abs(q), ga); px[((oy + y) * AW + ox + x) * 3 + c] = Math.max(0, Math.min(255, Math.round(q * 255))); } } return b64(px); });
  return { w: AW, h: AH, stats, out };
};
(window as any).__ready = true;
