/** Textures of the effects. Everything is data (light, distance, noise), so nothing is colour managed. */
import * as THREE from 'three/webgpu';

const BASE = `${(import.meta as any).env?.BASE_URL ?? '/'}assets/vfx/`.replace(/^\.\//, './');
const loader = new THREE.ImageBitmapLoader(); loader.setOptions({ imageOrientation: 'flipY', premultiplyAlpha: 'none', colorSpaceConversion: 'none' });

export async function tex(path: string, o: { wrap?: boolean; nearest?: boolean; mips?: boolean; aniso?: number; srgb?: boolean } = {}): Promise<THREE.Texture> {
  const img = await loader.loadAsync(BASE + path), t = new THREE.Texture(img as unknown as HTMLImageElement); t.flipY = false; t.name = path;
  t.wrapS = t.wrapT = o.wrap ? THREE.RepeatWrapping : THREE.ClampToEdgeWrapping; t.colorSpace = o.srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace; t.anisotropy = o.aniso ?? 1;
  const mips = o.mips ?? !o.nearest; t.generateMipmaps = mips; t.magFilter = o.nearest ? THREE.NearestFilter : THREE.LinearFilter; t.minFilter = o.nearest ? THREE.NearestFilter : mips ? THREE.LinearMipmapLinearFilter : THREE.LinearFilter; t.needsUpdate = true; return t;
}

export interface SoulsTextures { noise: THREE.Texture; flow: THREE.Texture; cracksA: THREE.Texture; cracksB: THREE.Texture; runes: THREE.Texture; torch: THREE.Texture; brazier: THREE.Texture; dustA: THREE.Texture; dustB: THREE.Texture; wispA: THREE.Texture; wispB: THREE.Texture; burst: THREE.Texture }
export async function loadSoulsTextures(): Promise<SoulsTextures> {
  const [noise, flow, cracksA, cracksB, runes, torch, brazier, dustA, dustB, wispA, wispB, burst] = await Promise.all([tex('souls/noise.png', { wrap: true }), tex('souls/flow.png', { wrap: true }), tex('souls/cracks_a.webp', { aniso: 8 }), tex('souls/cracks_b.webp', { aniso: 8 }), tex('souls/runes.webp', { aniso: 8 }),
    tex('souls/fire_torch_a.webp'), tex('souls/fire_brazier_a.webp'), tex('souls/smoke_burst_a.webp'), tex('souls/smoke_burst_b.webp'), tex('souls/smoke_wisp_a.webp'), tex('souls/smoke_wisp_b.webp'), tex('souls/burst_magic_a.webp')]);
  return { noise, flow, cracksA, cracksB, runes, torch, brazier, dustA, dustB, wispA, wispB, burst };
}

/* ------------------------------------------------------------------ retro: one sheet of sprites, drawn by dev/vfx.pixels.mjs */
export interface Strip { w: number; h: number; n: number; fps: number; loop: boolean; /** row of the ramp that colours it, -1 = colours as drawn */ pal: number; /** x, y of every frame in texels, from the top left */ at: Float32Array }
export interface Ramp { /** linear rgb, dark to bright */ rgb: Float32Array; n: number; row: number }
export interface RetroTextures { map: THREE.Texture; size: [number, number]; mist: THREE.Texture; /** the same clouds, read smoothly */ cloud: THREE.Texture; ramps: THREE.DataTexture; ramp: Record<string, Ramp>; strip: Record<string, Strip> }

export async function loadRetroTextures(): Promise<RetroTextures> {
  const top = new THREE.ImageBitmapLoader(); top.setOptions({ imageOrientation: 'none', premultiplyAlpha: 'none', colorSpaceConversion: 'none' }); const load = async (f: string) => new THREE.Texture(await top.loadAsync(BASE + 'retro/' + f) as unknown as HTMLImageElement);
  const [json, map, mist] = await Promise.all([new THREE.FileLoader().setResponseType('json').loadAsync(BASE + 'retro/fx.json') as Promise<any>, load('fx.png'), load('mist.png')]);
  // premultiplied, so that the half-size copies for far sprites get no dark rim. Every frame lies on a multiple of its size, copies never mix two of them
  map.colorSpace = THREE.SRGBColorSpace; map.premultiplyAlpha = true; map.flipY = false; map.magFilter = THREE.NearestFilter; map.minFilter = THREE.NearestMipmapNearestFilter; map.generateMipmaps = true; map.needsUpdate = true; map.name = 'vfx retro sheet';
  mist.colorSpace = THREE.NoColorSpace; mist.wrapS = mist.wrapT = THREE.RepeatWrapping; mist.magFilter = mist.minFilter = THREE.NearestFilter; mist.generateMipmaps = false; mist.flipY = false; mist.needsUpdate = true; mist.name = 'vfx retro mist';
  const cloud = mist.clone(); cloud.magFilter = cloud.minFilter = THREE.LinearFilter; cloud.needsUpdate = true; cloud.name = 'vfx retro cloud';
  const names = Object.keys(json.ramps), px = new Uint8Array(8 * names.length * 4), ramp: Record<string, Ramp> = {}, c = new THREE.Color();
  names.forEach((k, row) => { const list = (json.ramps[k] as string).split(' '), rgb = new Float32Array(list.length * 3); for (let i = 0; i < 8; i++) { const h = parseInt(list[Math.min(i, list.length - 1)], 16), o = (row * 8 + i) * 4; px[o] = h >> 16; px[o + 1] = h >> 8 & 255; px[o + 2] = h & 255; px[o + 3] = 255; if (i < list.length) { c.setHex(h); rgb.set([c.r, c.g, c.b], i * 3); } } ramp[k] = { rgb, n: list.length, row }; });
  const ramps = new THREE.DataTexture(px, 8, names.length, THREE.RGBAFormat); ramps.colorSpace = THREE.SRGBColorSpace; ramps.magFilter = ramps.minFilter = THREE.NearestFilter; ramps.needsUpdate = true; ramps.name = 'vfx retro ramps';
  const strip: Record<string, Strip> = {}; for (const k in json.sprites) { const s = json.sprites[k]; const one: Strip = { w: s.w, h: s.h, n: s.at.length, fps: s.fps, loop: s.loop, pal: -1, at: new Float32Array(s.at.flat()) }; if (s.pal) for (const r of names) strip[k + '_' + r] = { ...one, pal: ramp[r].row }; else strip[k] = one; }
  for (const [to, from] of [['burst_cyan', 'burst7_cyan'], ['burst_pink', 'burst6_pink'], ['burst_steel', 'burst6_steel']]) strip[to] = strip[from]; // every colour has its own star
  return { map, size: json.size, mist, cloud, ramps, ramp, strip };
}
