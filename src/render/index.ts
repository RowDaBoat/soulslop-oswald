/** Draws the game. Two complete looks are built at load, a swap only flips materials, layers and the active pipeline. How to draw effects: see api.ts. */
import * as THREE from 'three/webgpu';
import { onSetting, settings } from '../core/settings';
import type { Frame, IRenderStack, MaterialRole, StyleName, World } from '../core/types';
import { vfxLights } from './api';
import { AutoScale } from './autoscale';
import { bodies } from './bodies';
import { compileFrame, everything, made, watchPipelines } from './compile';
import { env } from './env';
import { Profiler } from './gpu';
import { baked } from './materials/arena';
import { buildLooks, whoIs, type LookSet } from './materials/build';
import { pending } from './materials/retro';
import type { Shared } from './materials/shared';
import { pace, PacedRenderer } from './pace';
import { fxU } from './passes/grade';
import { limitPictures, releasePictures, watchUploads } from './pictures';
import { RetroPipeline } from './retro';
import { rig } from './rig';
import { SoulsPipeline, type AAMode, type Quality } from './souls';
import { picturesOf, press, squeeze } from './squeeze';
import { view } from './view';

/** the finished souls picture never has more pixels than this (2980 x 1676): on larger screens nobody sees them and everybody pays for them. The retro one always has those of the screen, it
 *  is made of squares, and a square that is stretched gets soft edges */
const MAX_PIXELS = 5e6;
/** the scene is never drawn larger than this share of the finished picture, and no texture of a model is larger than that */
const LEVEL: Record<Quality, { scale: number; texture: number }> = { high: { scale: 1, texture: 4096 }, medium: { scale: .85, texture: 2048 }, low: { scale: .67, texture: 1024 } };
/** about how many pipelines a look needs, for the loading bar */
const PIPELINES = { souls: 80, retro: 60 } as const;
/** a frame in which no time passes */
const STILL: Frame = { dt: 0, realDt: 1 / 60, time: 0, frame: 0 };

export interface RenderStack extends IRenderStack {
  readonly profiler: Profiler;
  readonly souls: SoulsPipeline;
  readonly retro: RetroPipeline;
  readonly quality: Quality;
  /** share of the canvas resolution the souls scene is drawn at, .5..1. While `auto` is on it follows the GPU */
  scale: number;
  auto: boolean;
  /** milliseconds of GPU work per frame, median of the last measurements (0 until known) */
  readonly gpuMs: number;
  /** colour behind everything, black in the game */
  setBackground(hex: number): void;
}

class Stack implements RenderStack {
  readonly fx = { damage: 0, lowHealth: 0, death: 0, heal: 0, focus: 0 };
  quality: Quality;
  scale: number;
  auto: boolean;
  profiler!: Profiler; souls!: SoulsPipeline; retro!: RetroPipeline;
  private look: StyleName = 'souls';
  private w!: World; private r!: THREE.WebGPURenderer; private scaler!: AutoScale;
  private readonly aa: AAMode;
  private readonly looks = new Map<THREE.Mesh, LookSet>(); private readonly compiled = new Set<StyleName>();
  /** what is being compiled while other things are still loading */
  private readonly early: Promise<void>[] = []; private soon = 0;
  /** textures that are being packed. Nothing may draw them before that is done */
  private readonly packing: Promise<void>[] = [];
  /** size of the canvas in pixels for each look, and of its place on the page */
  private readonly canvas: Record<StyleName, [number, number]> = { souls: [16, 16], retro: [16, 16] }; private box: [number, number] = [16, 16];
  private frame = 0; private drawnScale = 0;

  constructor(private readonly query = new URLSearchParams(location.search)) {
    const asked = (['low', 'medium', 'high'] as const).find(x => x === query.get('quality'));
    this.quality = asked ?? settings.quality ?? 'high';
    if (this.quality !== 'high') limitPictures(LEVEL[this.quality].texture);
    if (!asked) onSetting(key => { if (key === 'quality') this.setQuality(settings.quality ?? 'high'); });
    this.aa = (['taa', 'smaa', 'fxaa', 'none'] as const).find(x => x === query.get('aa')) ?? 'taa';
    this.scale = Number(query.get('scale')) || LEVEL[this.quality].scale;
    this.auto = !query.get('scale') && !query.has('manual');
  }

  get style(): StyleName { return this.look; }
  get gpuMs(): number { return this.scaler?.ms ?? 0; }

  createRenderer(): THREE.WebGPURenderer {
    return new PacedRenderer({ antialias: false, powerPreference: 'high-performance', alpha: false } as any);
  }

  async init(w: World): Promise<void> {
    const r = this.r = w.renderer;
    this.w = w;
    r.toneMapping = THREE.NoToneMapping;
    r.shadowMap.enabled = false; // the rig draws its own
    watchPipelines(r);
    watchUploads(r);
    void press(r);
    env.init(r);
    this.profiler = new Profiler(r);
    this.scaler = new AutoScale(this.profiler, (r.backend as any).device?.features?.has('timestamp-query') === true, LEVEL[this.quality].scale);
    pace.work = () => this.look === 'souls' ? this.profiler.quantile('frame', .5, 24) : 0;
    for (const l of Object.values(vfxLights)) w.scene.add(l);
    this.souls = new SoulsPipeline(r, this.aa, this.profiler);
    this.souls.setQuality(this.quality);
    this.retro = new RetroPipeline(r, this.profiler);
    if (this.query.get('style') === 'retro') this.setStyle('retro');
    this.compileEarly();
  }

  adopt(root: THREE.Object3D, role: MaterialRole): void {
    this.packing.push(squeeze(this.r, picturesOf(root)));
    if (role === 'arena') this.packing.push(squeeze(this.r, [[baked.direct, 'mask'], [baked.indirect, 'light']]));
    buildLooks(root, role, this.looks, this.look);
    this.compileEarly();
    if (role !== 'character') return;
    bodies.adopt(root, whoIs(root));
    rig.casterRoots.push(root);
    const twin = (m: THREE.Material): THREE.Material => (m as Shared)._shadow!;
    root.traverse(o => {
      const look = this.looks.get(o as THREE.Mesh)?.souls;
      if (look) rig.addCaster(o as THREE.Mesh, Array.isArray(look) ? look.map(twin) : twin(look));
    });
  }

  /** From the pause menu, applies at once: size of the scene, shadows, samples, reflections. Only the size of the textures waits for the next start */
  private setQuality(q: Quality): void {
    this.quality = q;
    this.souls.setQuality(q);
    this.scaler.setLargest(LEVEL[q].scale);
    if (!this.query.get('scale')) this.scale = LEVEL[q].scale;
    pace.restart();
  }
  setStyle(s: StyleName): void {
    if (s === this.look) return;
    this.wear(s);
    this.fitCanvas();
    pace.look = s;
    if (s === 'souls') this.souls?.reset();
  }
  private wear(s: StyleName): void {
    this.look = s;
    for (const [mesh, l] of this.looks) mesh.material = l[s];
  }
  setBackground(hex: number): void {
    this.r.setClearColor(hex, 1);
    this.souls.setBackground(hex);
  }

  /**
   * Compiles one look, or both. The one that is not on the screen is done in small slices, the game may go on meanwhile. At the end it is drawn once for real: textures, shadow maps and
   * full-screen passes are warm then, and the first swap costs no more than any other.
   */
  async precompile(style?: StyleName): Promise<void> {
    const other = this.look === 'souls' ? 'retro' : 'souls';
    for (const s of style ? [style] : [this.look, other]) if (!this.compiled.has(s as StyleName)) await this.warm(s as StyleName);
  }
  isReady(s: StyleName): boolean { return this.compiled.has(s); }

  /** the driver has nothing to do while files arrive: whatever is here already gets compiled for the look that will be shown first */
  private compileEarly(): void {
    if (this.w.flow !== 'loading' || this.compiled.size) return;
    clearTimeout(this.soon);
    this.soon = setTimeout(() => { this.early.push(Promise.all(this.packing).then(() => compileFrame(this.r, () => this.whole(this.look)))); });
  }
  /** a frame of one look with everything in it, for warming up */
  private whole(s: StyleName): void {
    this.w.scene.updateMatrixWorld(); // a mirrored thing needs another pipeline
    everything(this.w.scene, () => {
      rig.warming = true;
      this.drawAs(s);
      rig.warming = false;
    });
  }
  private async warm(s: StyleName): Promise<void> {
    const { events } = this.w, first = !this.compiled.size, from = first ? { asked: 0, ready: 0 } : { ...made };
    let told = 0;
    const bar = setInterval(() => {
      const share = (made.ready - from.ready) / Math.max(PIPELINES[s], made.asked - from.asked);
      if (this.w.flow !== 'loading' || share <= told) return;
      told = share;
      events?.emit('loading', { progress: first ? .7 + .27 * share : .97 + .015 * share, label: 'Lighting the torches' });
    }, 100);
    try {
      await Promise.all([...pending, ...this.packing, env.settled]);
      rig.update(STILL, this.w.arena);
      rig.settle();
      clearTimeout(this.soon);
      await Promise.all([...this.early, compileFrame(this.r, () => this.whole(s), s !== this.look && this.w.flow !== 'loading')]);
      this.whole(s);
      if (s === 'souls') this.souls.reset();
      this.draw(); // what the player looks at comes last
    } finally { clearInterval(bar); }
    this.compiled.add(s);
    performance.mark(`${s} is ready`);
    if (this.compiled.size === 2) void releasePictures();
  }
  /** a frame of the other look on the way: nobody sees it when `draw` follows */
  private drawAs(s: StyleName): void {
    const now = this.look;
    this.wear(s);
    this.draw();
    this.wear(now);
  }
  private draw(f = STILL): void {
    view.out.value.set(...this.canvas[this.look]);
    if (this.look === 'souls') this.souls.render(this.w.scene, this.w.camera, this.frame);
    else this.retro.render(this.w.scene, this.w.camera, f);
  }

  resize(width: number, height: number): void {
    const dense = devicePixelRatio || 1, wide = (k: number): [number, number] => [Math.max(16, Math.round(width * k)), Math.max(16, Math.round(height * k))];
    this.canvas.souls = wide(Math.min(dense, Math.sqrt(MAX_PIXELS / Math.max(1, width * height))));
    this.canvas.retro = wide(dense);
    this.box = [width, height];
    this.w.camera.aspect = width / Math.max(1, height);
    this.w.camera.updateProjectionMatrix();
    this.fitCanvas();
    this.applySize();
    pace.restart();
  }
  /** gives the canvas the size that the look on the screen wants */
  private fitCanvas(): void {
    const [w, h] = this.canvas[this.look], [width, height] = this.box, { domElement: c } = this.r, dense = devicePixelRatio || 1, exact = this.look === 'retro';
    if (c.width !== w || c.height !== h) {
      this.r.setPixelRatio(1);
      this.r.setSize(w, h, false);
    }
    // one pixel of the retro canvas on one of the screen, whatever the browser makes of half pixels at a density like 1.25
    c.style.width = `${exact ? w / dense : width}px`;
    c.style.height = `${exact ? h / dense : height}px`;
  }
  private applySize(): void {
    const [w, h] = this.canvas.souls, even = (n: number): number => Math.max(16, Math.round(n * this.scale / 2) * 2);
    this.drawnScale = this.scale;
    this.souls.resize(even(w), even(h), w, h);
    this.retro.resize(...this.canvas.retro);
  }

  render(f: Frame): void {
    this.frame++;
    view.time.value += f.realDt;
    const ease = Math.min(1, f.realDt * 14);
    for (const k in fxU) {
      const u = fxU[k as keyof typeof fxU], want = Math.min(1, Math.max(0, this.fx[k as keyof typeof fxU]));
      u.value += (want - u.value) * ease;
    }
    const cam = this.w.camRig;
    view.gap.value += ((cam && cam.mode !== 'cinematic' ? 1 : .001) - view.gap.value) * ease;
    if (this.auto && this.look === 'souls' && pace.calmest) this.scale = this.scaler.update(f.realDt, pace.frame);
    if (Math.abs(this.scale - this.drawnScale) > 1e-3) this.applySize();
    this.w.scene.updateMatrixWorld();
    this.w.player?.character.worldPos('spine_02', view.knight.value);
    bodies.update();
    rig.update(f, this.w.arena);
    this.profiler.frame(() => this.draw(f), this.auto && this.look === 'souls' && (this.frame & 1) === 0);
  }
}
export const createRenderStack = (): RenderStack => new Stack();
