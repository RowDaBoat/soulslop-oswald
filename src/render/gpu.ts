/** Small helpers for full-screen passes, render targets and GPU timing. */
import * as THREE from 'three/webgpu';
import { ivec2, screenCoordinate, uv } from './tsl';

export interface RTOptions {
  type?: THREE.TextureDataType;
  format?: THREE.PixelFormat;
  linear?: boolean;
  depth?: boolean;
  count?: number;
}

export function makeRT(name: string, o: RTOptions = {}): THREE.RenderTarget {
  const filter = o.linear === false ? THREE.NearestFilter : THREE.LinearFilter;
  const t = new THREE.RenderTarget(4, 4, {
    type: o.type ?? THREE.HalfFloatType,
    format: o.format ?? THREE.RGBAFormat,
    depthBuffer: !!o.depth,
    samples: 0,
    count: o.count ?? 1,
    minFilter: filter,
    magFilter: filter,
    generateMipmaps: false,
    colorSpace: THREE.NoColorSpace,
  });
  t.texture.name = name;
  return t;
}

/** One full-screen triangle with a TSL fragment. */
export class Pass {
  readonly mat = new THREE.NodeMaterial();
  readonly quad: THREE.QuadMesh;

  constructor(readonly name: string, fragment: any) {
    const m = this.mat;
    m.name = name;
    m.fragmentNode = fragment;
    m.depthTest = m.depthWrite = false;
    m.blending = THREE.NoBlending;
    m.fog = m.toneMapped = false;
    this.quad = new THREE.QuadMesh(m);
    this.quad.name = name;
    this.quad.frustumCulled = false;
  }

  render(r: THREE.WebGPURenderer, target: THREE.RenderTarget | null): void {
    const clear = r.autoClear, old = r.getRenderTarget(), mrt = r.getMRT();
    r.setMRT(null);
    r.setRenderTarget(target);
    r.autoClear = true;
    this.quad.render(r);
    r.setRenderTarget(old);
    r.setMRT(mrt);
    r.autoClear = clear;
  }
}

/** integer texel of the current fragment */
export const texel: any = ivec2(screenCoordinate.xy);
export const quadUV: any = uv();

/**
 * GPU time per named section, from timestamp queries. Only measures while `on` (or when forced).
 * Passes overlap on the GPU (the next one starts its vertices while the last one still shades), so a section is charged from the end of the section
 * before it to its own end. Other programs that use the GPU at the same moment add to that: the low quantiles are the honest ones on a busy machine.
 */
export class Profiler {
  on = false;
  private readonly hist = new Map<string, number[]>();
  private readonly pool: THREE.GPUTimer[] = [];
  private last: Promise<number> = Promise.resolve(0);

  constructor(private readonly r: THREE.WebGPURenderer) {}

  /** a whole frame: from its first pass to its last */
  frame(run: () => void, force = false): void {
    if (!this.on && !force) return run();
    this.time(run, v => { this.add('frame', v.delta); });
  }
  section(name: string, run: () => void): void {
    if (!this.on) return run();
    const before = this.last;
    this.last = new Promise<number>(done => {
      this.time(run, async v => {
        const end = await before;
        this.add(name, v.end! - Math.max(end, v.start!));
        done(v.end!);
      }, async () => done(await before));
    });
  }
  private time(run: () => void, ok: (v: { start: number | null; end: number | null; delta: number }) => void, none?: () => void): void {
    const t = this.pool.pop() ?? new THREE.GPUTimer(this.r);
    t.begin();
    run();
    void t.end().then(v => {
      this.pool.push(t);
      if (v && v.delta > 0) ok(v); else none?.();
    });
  }
  private add(name: string, ms: number): void {
    let h = this.hist.get(name);
    if (!h) this.hist.set(name, h = []);
    h.push(ms);
    if (h.length > 240) h.shift();
  }

  /** the given quantile (0..1) of the last `last` measurements, 0 while there are none */
  quantile(name: string, q: number, last = 240): number {
    const h = this.hist.get(name);
    if (!h?.length) return 0;
    const s = h.slice(-last).sort((a, b) => a - b);
    return s[Math.min(s.length - 1, Math.floor(q * s.length))];
  }
  count(name: string): number { return this.hist.get(name)?.length ?? 0; }

  /** { section: [fastest, 10 %, median, samples] } in milliseconds */
  report(): Record<string, number[]> {
    const o: Record<string, number[]> = {};
    for (const [k, h] of this.hist) o[k] = [+this.quantile(k, 0).toFixed(2), +this.quantile(k, .1).toFixed(2), +this.quantile(k, .5).toFixed(2), h.length];
    return o;
  }
  reset(): void { this.hist.clear(); }
}
