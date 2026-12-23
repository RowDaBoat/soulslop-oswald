/**
 * Textures at a quarter of their size. The pictures come as webp, but unpacked every texel takes four bytes, on the graphics card more than 1.6 GB in all. So the card packs them itself as they
 * come in: BC7 for colours and masks, BC5 for normals, BC6H for baked light. One byte per texel, a loss that nobody finds without a magnifier, and less for the card to read in every frame.
 * All desktop cards know these formats. Where they are missing everything stays as it was.
 */
import * as THREE from 'three/webgpu';

/** what a texture holds. It says how it is packed and how two texels are mixed: colours as light, masks as numbers, normals keep their length, light is baked light in half floats */
export type Kind = 'color' | 'mask' | 'normal' | 'light';
const FORMAT: Record<Kind, GPUTextureFormat> = { color: 'bc7-rgba-unorm-srgb', mask: 'bc7-rgba-unorm', normal: 'bc5-rg-unorm', light: 'bc6h-rgb-ufloat' };
const SLOTS = [['map', 'color'], ['emissiveMap', 'color'], ['normalMap', 'normal'], ['roughnessMap', 'mask'], ['metalnessMap', 'mask'], ['aoMap', 'mask']] as const;
/** pictures with fewer texels are not worth it */
const SMALL = 256 * 256;
interface Halves { data: Uint16Array<ArrayBuffer>; width: number; height: number }
/** three hands on whatever texture of the card it is given */
type Packed = THREE.Texture & { isExternalTexture?: boolean; sourceTexture?: GPUTexture };

/** the next smaller level of a picture */
const LEVELS = /* wgsl */`
override KIND: u32;
@group(0) @binding(0) var large: texture_2d<f32>;
@group(0) @binding(1) var small: texture_storage_2d<rgba8unorm, write>;
fn open(c: vec4f) -> vec4f {
  if (KIND == 1) { return vec4f(select(pow((c.rgb + .055) / 1.055, vec3f(2.4)), c.rgb / 12.92, c.rgb <= vec3f(.04045)), c.a); }
  if (KIND == 2) { return c * 2 - 1; }
  return c;
}
fn shut(c: vec4f) -> vec4f {
  if (KIND == 1) { return vec4f(select(1.055 * pow(c.rgb, vec3f(1 / 2.4)) - .055, c.rgb * 12.92, c.rgb <= vec3f(.0031308)), c.a); }
  if (KIND == 2) { return vec4f(normalize(c.xyz + vec3f(0, 0, 1e-4)) * .5 + .5, 1); }
  return c;
}
@compute @workgroup_size(8, 8) fn shrink(@builtin(global_invocation_id) id: vec3u) {
  let size = textureDimensions(small); let full = textureDimensions(large);
  if (any(id.xy >= size)) { return; }
  let p = (vec2f(id.xy) + .5) * vec2f(full) / vec2f(size) - .5; let f = fract(p); let i = vec2i(floor(p)); let last = vec2i(full) - 1;
  let a = open(textureLoad(large, clamp(i, vec2i(0), last), 0)); let b = open(textureLoad(large, clamp(i + vec2i(1, 0), vec2i(0), last), 0));
  let c = open(textureLoad(large, clamp(i + vec2i(0, 1), vec2i(0), last), 0)); let d = open(textureLoad(large, clamp(i + 1, vec2i(0), last), 0));
  textureStore(small, id.xy, shut(mix(mix(a, b, f.x), mix(c, d, f.x), f.y)));
}`;

/** four by four texels become sixteen bytes */
const BLOCKS = /* wgsl */`
struct Place { offset: u32, stride: u32 }
@group(0) @binding(0) var picture: texture_2d<f32>;
@group(0) @binding(1) var<storage, read_write> blocks: array<vec4u>;
@group(0) @binding(2) var<uniform> place: Place;
var<private> texel: array<vec4f, 16>;
var<private> word: vec4u;
fn put(at: u32, value: u32, bits: u32) {
  let i = at >> 5; let s = at & 31;
  word[i] |= value << s;
  if (s + bits > 32) { word[i + 1] |= value >> (32 - s); }
}
fn load(id: vec2u) -> bool {
  let size = textureDimensions(picture);
  if (any(id >= (size + 3) / 4)) { return false; }
  for (var i = 0u; i < 16; i++) { texel[i] = textureLoad(picture, min(id * 4 + vec2u(i & 3, i >> 2), size - 1), 0); }
  return true;
}
fn store(id: vec2u, v: vec4u) { blocks[place.offset + id.y * place.stride + id.x] = v; }

// BC7 and BC6H: one line through the colours of the block with sixteen steps on it
const STEP = array<f32, 16>(0, 4 / 64., 9 / 64., 13 / 64., 17 / 64., 21 / 64., 26 / 64., 30 / 64., 34 / 64., 38 / 64., 43 / 64., 47 / 64., 51 / 64., 55 / 64., 60 / 64., 1);
var<private> start: vec4f;
var<private> stop: vec4f;
var<private> steps: array<u32, 16>;
/** the nearest end that the format knows. BC7: 7 bits for each channel and one shared lowest bit, BC6H: 10 bits */
fn known(e: vec4f, light: bool) -> vec4f {
  if (light) { return clamp(round((e - 32) / 64), vec4f(0), vec4f(1023)) * 64 + 32; }
  let even = clamp(round(e * .5), vec4f(0), vec4f(127)) * 2; let odd = clamp(round((e - 1) * .5), vec4f(0), vec4f(127)) * 2 + 1;
  return select(odd, even, distance(even, e) < distance(odd, e));
}
fn fit(light: bool) {
  var mean = vec4f(0);
  for (var i = 0; i < 16; i++) { mean += texel[i] / 16; }
  // the direction in which they spread most
  var spread = mat4x4f();
  for (var i = 0; i < 16; i++) { let d = texel[i] - mean; spread += mat4x4f(d * d.x, d * d.y, d * d.z, d * d.w); }
  var most = 0; for (var j = 1; j < 4; j++) { if (spread[j][j] > spread[most][most]) { most = j; } }
  var axis = spread[most];
  for (var n = 0; n < 6; n++) { axis = spread * (axis / max(length(axis), 1e-6)); }
  axis /= max(length(axis), 1e-6);
  var low = 0.; var high = 0.;
  for (var i = 0; i < 16; i++) { let t = dot(texel[i] - mean, axis); low = min(low, t); high = max(high, t); }
  var a = mean + axis * low; var b = mean + axis * high;
  // the best steps for these ends, then the best ends for these steps, and once more
  var best = 1e20; var pick = steps;
  for (var n = 0; n < 3; n++) {
    a = known(a, light); b = known(b, light);
    let d = b - a; let k = 15 / max(dot(d, d), 1e-3); var error = 0.;
    var aa = 0.; var ab = 0.; var bb = 0.; var xa = vec4f(0); var xb = vec4f(0);
    for (var i = 0; i < 16; i++) {
      let s = u32(clamp(round(dot(texel[i] - a, d) * k), 0, 15)); let w = STEP[s]; let v = 1 - w; let e = a + d * w - texel[i];
      pick[i] = s; error += dot(e, e);
      aa += v * v; ab += v * w; bb += w * w; xa += texel[i] * v; xb += texel[i] * w;
    }
    if (error < best) { best = error; steps = pick; start = a; stop = b; }
    let det = aa * bb - ab * ab;
    if (det < 1e-3) { break; }
    a = (xa * bb - xb * ab) / det; b = (xb * aa - xa * ab) / det;
  }
  // the highest bit of the first step is not stored, it has to be 0
  if (steps[0] > 7) { let s = start; start = stop; stop = s; for (var i = 0; i < 16; i++) { steps[i] = 15 - steps[i]; } }
}
fn putSteps() { put(65, steps[0], 3); for (var i = 1u; i < 16; i++) { put(64 + i * 4, steps[i], 4); } }

@compute @workgroup_size(8, 8) fn bc7(@builtin(global_invocation_id) id: vec3u) {
  if (!load(id.xy)) { return; }
  for (var i = 0; i < 16; i++) { texel[i] *= 255; }
  fit(false);
  let a = vec4u(start); let b = vec4u(stop);
  word = vec4u(64, 0, 0, 0); // mode 6
  for (var j = 0u; j < 4; j++) { put(7 + j * 14, a[j] >> 1, 7); put(14 + j * 14, b[j] >> 1, 7); }
  put(63, a.x & 1, 1); put(64, b.x & 1, 1);
  putSteps();
  store(id.xy, word);
}
@compute @workgroup_size(8, 8) fn bc6(@builtin(global_invocation_id) id: vec3u) {
  if (!load(id.xy)) { return; }
  // the line runs through the bits of half floats: even steps for the eye
  for (var i = 0; i < 16; i++) { let c = max(texel[i], vec4f(0)); texel[i] = vec4f(f32(pack2x16float(c.xw * vec2f(1, 0))), f32(pack2x16float(c.yw * vec2f(1, 0))), f32(pack2x16float(c.zw * vec2f(1, 0))), 0) * 64 / 31; }
  fit(true);
  let a = vec4u(start) / 64; let b = vec4u(stop) / 64;
  word = vec4u(3, 0, 0, 0); // mode 11
  for (var j = 0u; j < 3; j++) { put(5 + j * 10, a[j], 10); put(35 + j * 10, b[j], 10); }
  putSteps();
  store(id.xy, word);
}

// BC5: x and y by themselves, each with its largest and smallest value and six steps between them. The shader knows how long a normal is and finds z
fn line(c: i32) -> vec2u {
  var low = 1.; var high = 0.;
  for (var i = 0; i < 16; i++) { low = min(low, texel[i][c]); high = max(high, texel[i][c]); }
  word = vec4u(u32(high * 255 + .5) | (u32(low * 255 + .5) << 8), 0, 0, 0);
  for (var i = 0u; i < 16; i++) { let t = u32(round((high - texel[i][c]) * 7 / max(high - low, 1e-3))); put(16 + i * 3, select(select(t + 1, 1u, t == 7), 0u, t == 0), 3); }
  return word.xy;
}
@compute @workgroup_size(8, 8) fn bc5(@builtin(global_invocation_id) id: vec3u) {
  if (!load(id.xy)) { return; }
  let x = line(0); let y = line(1);
  store(id.xy, vec4u(x, y));
}`;

interface Tools { device: GPUDevice; shrink: Record<Exclude<Kind, 'light'>, GPUComputePipeline>; encode: Record<Kind, GPUComputePipeline> }
let tools: Promise<Tools | null> | null = null;
/** Compiles what is needed for it. Call early, the driver takes half a second */
export const press = (r: THREE.WebGPURenderer): Promise<Tools | null> => tools ??= build(r).catch(e => {
  console.warn('textures stay unpacked:', e);
  return null;
});
async function build(r: THREE.WebGPURenderer): Promise<Tools | null> {
  const device = (r.backend as any).device as GPUDevice;
  if (!device.features.has('texture-compression-bc')) return null;
  const levels = device.createShaderModule({ label: 'smaller levels', code: LEVELS }), blocks = device.createShaderModule({ label: 'texture blocks', code: BLOCKS });
  const make = (module: GPUShaderModule, entryPoint: string, constants?: Record<string, number>): Promise<GPUComputePipeline> => device.createComputePipelineAsync({ layout: 'auto', compute: { module, entryPoint, constants } });
  const [mask, color, normal, bc7, bc5, bc6] = await Promise.all([make(levels, 'shrink', { KIND: 0 }), make(levels, 'shrink', { KIND: 1 }), make(levels, 'shrink', { KIND: 2 }), make(blocks, 'bc7'), make(blocks, 'bc5'), make(blocks, 'bc6')]);
  return { device, shrink: { mask, color, normal }, encode: { mask: bc7, color: bc7, normal: bc5, light: bc6 } };
}

/** uploads a picture, makes its smaller levels and packs them all */
function pack({ device, shrink, encode }: Tools, picture: ImageBitmap | Halves, kind: Kind, count: number, label: string): GPUTexture {
  const { width, height } = picture, use = GPUTextureUsage, plain = picture instanceof ImageBitmap;
  const loose = device.createTexture({ label: 'unpacked', size: [width, height], mipLevelCount: count, ...(plain ? { format: 'rgba8unorm', usage: use.TEXTURE_BINDING | use.COPY_DST | use.STORAGE_BINDING | use.RENDER_ATTACHMENT } : { format: 'rgba16float', usage: use.TEXTURE_BINDING | use.COPY_DST }) });
  const packed = device.createTexture({ label, size: [width, height], mipLevelCount: count, format: FORMAT[kind], usage: use.TEXTURE_BINDING | use.COPY_DST });
  if (plain) device.queue.copyExternalImageToTexture({ source: picture }, { texture: loose }, [width, height]);
  else device.queue.writeTexture({ texture: loose }, picture.data, { bytesPerRow: width * 8 }, [width, height]);

  // where the blocks of each level lie: rows of sixteen, a copy wants them in steps of 256 bytes
  let end = 0;
  const parts = Array.from({ length: count }, (_, level) => {
    const w = Math.ceil(Math.max(1, width >> level) / 4), h = Math.ceil(Math.max(1, height >> level) / 4), part = { level, w, h, stride: Math.ceil(w / 16) * 16, offset: end };
    end += part.stride * h;
    return part;
  });
  const blocks = device.createBuffer({ size: end * 16, usage: GPUBufferUsage.STORAGE | GPUBufferUsage.COPY_SRC });
  const places = device.createBuffer({ size: count * 256, usage: GPUBufferUsage.UNIFORM, mappedAtCreation: true }), numbers = new Uint32Array(places.getMappedRange());
  for (const p of parts) numbers.set([p.offset, p.stride], p.level * 64);
  places.unmap();

  const work = device.createCommandEncoder(), pass = work.beginComputePass(), view = (level: number): GPUTextureView => loose.createView({ baseMipLevel: level, mipLevelCount: 1 });
  const run = (pipeline: GPUComputePipeline, x: number, y: number, ...bound: GPUBindingResource[]): void => {
    pass.setPipeline(pipeline);
    pass.setBindGroup(0, device.createBindGroup({ layout: pipeline.getBindGroupLayout(0), entries: bound.map((resource, binding) => ({ binding, resource })) }));
    pass.dispatchWorkgroups(Math.ceil(x / 8), Math.ceil(y / 8));
  };
  if (kind !== 'light') for (let level = 1; level < count; level++) run(shrink[kind], Math.max(1, width >> level), Math.max(1, height >> level), view(level - 1), view(level));
  for (const p of parts) run(encode[kind], p.w, p.h, view(p.level), { buffer: blocks }, { buffer: places, offset: p.level * 256, size: 8 });
  pass.end();
  for (const p of parts) work.copyBufferToTexture({ buffer: blocks, offset: p.offset * 16, bytesPerRow: p.stride * 16 }, { texture: packed, mipLevel: p.level }, [p.w * 4, p.h * 4]);
  device.queue.submit([work.finish()]);
  for (const x of [loose, blocks, places]) x.destroy(); // the card keeps them until it is done
  return packed;
}

/** Packs textures before they are drawn for the first time. Their decoded pictures are given back at once. In between the page gets its turn, a bar may be filling up */
export async function squeeze(r: THREE.WebGPURenderer, textures: Iterable<readonly [THREE.Texture | null, Kind]>): Promise<void> {
  const all = [...textures], t = await press(r);
  if (!t) return;
  // several textures may share one picture
  const found = new Map<THREE.Texture['source'], Map<Kind, Set<Packed>>>();
  for (const [x, kind] of all) {
    const p = x?.source.data as ImageBitmap | Halves | undefined;
    if (!x || !p || !(p instanceof ImageBitmap || kind === 'light') || p.width % 4 || p.height % 4 || p.width * p.height < SMALL) continue;
    let kinds = found.get(x.source);
    if (!kinds) found.set(x.source, kinds = new Map());
    kinds.set(kind, (kinds.get(kind) ?? new Set()).add(x));
  }
  let slice = performance.now();
  for (const [source, kinds] of found) {
    if (performance.now() - slice > 12) {
      await new Promise(go => setTimeout(go));
      slice = performance.now();
    }
    const p = source.data as ImageBitmap | Halves;
    for (const [kind, same] of kinds) {
      const [first] = same, packed = pack(t, p, kind, first.generateMipmaps ? Math.floor(Math.log2(Math.max(p.width, p.height))) + 1 : 1, first.name);
      for (const x of same) {
        x.dispose(); // three forgets the loose one, in case it has been drawn already
        x.isExternalTexture = true;
        x.sourceTexture = packed;
      }
    }
    source.data = { width: p.width, height: p.height }; // that is still asked for
    if (p instanceof ImageBitmap) p.close();
  }
}

/** the pictures of a model */
export function* picturesOf(root: THREE.Object3D): Generator<readonly [THREE.Texture | null, Kind]> {
  const seen = new Set<THREE.Material>(), list: THREE.MeshStandardMaterial[] = [];
  root.traverse(o => { for (const m of [(o as THREE.Mesh).material ?? []].flat()) if (!seen.has(m)) { seen.add(m); list.push(m as THREE.MeshStandardMaterial); } });
  for (const m of list) for (const [slot, kind] of SLOTS) if (m[slot]) yield [m[slot], kind];
}
