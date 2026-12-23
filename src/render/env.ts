/** Surroundings for reflections and ambient light on moving things: one prefiltered picture of the room, corrected for where the surface stands. */
import * as THREE from 'three/webgpu';
import { compileFrame } from './compile';
import { cubeTexture, float, max, min, renderGroup, uniform, vec3 } from './tsl';

const uni = (v: any, t?: string): any => uniform(v, t).setGroup(renderGroup);

class Env {
  /** the room as a box, and the point the picture was taken from */
  readonly boxMin = uni(new THREE.Vector3(-11, 0, -13)); readonly boxMax = uni(new THREE.Vector3(11, 11, 13)); readonly probe = uni(new THREE.Vector3(0, 1.7, 0));
  readonly intensity = uni(1);
  /** false until a picture of the real room is in place */
  ready = false;
  private readonly maxLod = uni(5); private tex: any = null;

  private gen!: THREE.PMREMGenerator; private filter: Promise<void> = Promise.resolve();
  /** resolves when the picture of the room is in place */
  settled: Promise<void> = Promise.resolve();

  /** Needs an initialised renderer. Starts with a dim grey room, so materials can be built at any time, and compiles the filters for the real one while its picture is on the way. */
  init(r: THREE.WebGPURenderer): void {
    if (this.tex) return;
    const half = (v: number): number => THREE.DataUtils.toHalfFloat(v);
    const flat = (rgb: number[], w: number, h: number): THREE.DataTexture => {
      const t = new THREE.DataTexture(Uint16Array.from({ length: w * h * 4 }, (_, i) => half([...rgb, 1][i & 3])), w, h, THREE.RGBAFormat, THREE.HalfFloatType);
      t.minFilter = t.magFilter = THREE.LinearFilter;
      t.needsUpdate = true;
      return t;
    };
    const grey = new THREE.CubeTexture(Array.from({ length: 6 }, () => flat([.03, .035, .045], 1, 1)) as any);
    grey.type = THREE.HalfFloatType;
    grey.generateMipmaps = false;
    grey.needsUpdate = true;
    this.tex = cubeTexture(grey);
    this.maxLod.value = 0;

    this.gen = new THREE.PMREMGenerator(r);
    const sample = flat([0, 0, 0], 4, 2);
    sample.mapping = THREE.EquirectangularReflectionMapping;
    let small: THREE.RenderTarget | null = null;
    this.filter = compileFrame(r, () => { small = this.gen.fromEquirectangular(sample, small as any) as any; });
  }
  set(t: THREE.Texture): void {
    this.tex.value = t;
    this.maxLod.value = t.mipmaps!.length - 1;
    this.ready = true;
  }
  /** from an equirectangular picture, e.g. env/reflection.hdr */
  fromEquirect(_r: THREE.WebGPURenderer, t: THREE.Texture): void {
    t.mapping = THREE.EquirectangularReflectionMapping;
    this.settled = this.filter.then(() => this.set(this.gen.fromEquirectangular(t).texture));
  }
  /** photographs the scene from the probe point */
  capture(r: THREE.WebGPURenderer, s: THREE.Scene, layers: number): void {
    const rt = new THREE.CubeRenderTarget(256, { type: THREE.HalfFloatType, generateMipmaps: false }), c = new THREE.CubeCamera(.1, 60, rt);
    c.position.copy(this.probe.value as THREE.Vector3);
    c.layers.mask = layers;
    for (const k of c.children) k.layers.mask = layers;
    c.update(r as any, s);
    this.set(this.gen.fromCubemap(rt.texture as any).texture);
  }

  /** direction from the probe to where the ray p + d leaves the box */
  private dir(p: any, d: any): any {
    const m = max(this.boxMax.sub(p).div(d), this.boxMin.sub(p).div(d)), t = min(min(m.x, m.y), m.z).max(0);
    return p.add(d.mul(t)).sub(this.probe);
  }
  /** radiance arriving from direction d (world) at p, blurred for this roughness */
  radiance(p: any, d: any, rough: any): any {
    const e = vec3(1e-4), q: any = d.add(d.abs().lessThan(e).select(e, vec3(0))).toVar(), r = float(rough).clamp(0, 1);
    return this.tex.sample(this.dir(p, q)).level(this.maxLod.mul(r).mul(float(2).sub(r))).rgb.mul(this.intensity);
  }
  /** what a white matte surface with this normal reflects */
  irradiance(p: any, n: any): any { return this.radiance(p, n, float(1)); }
}
export const env = new Env();
