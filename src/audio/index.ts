/**
 * Sound and music. init() downloads and decodes without making a sound. The first key or click calls unlock(), only then an AudioContext is made: one that is
 * made earlier puts a warning into every console. Whatever happens before that is remembered as far as it matters: the volume, the look, the state of the game.
 */
import { Vector3 } from 'three/webgpu';
import type { EventBus, GameEvents } from '../core/events';
import { onSetting, settings } from '../core/settings';
import type { Frame, IAudio, StyleName, World } from '../core/types';
import { Bank, RATE } from './bank';
import { Director } from './director';
import { Engine, glide } from './engine';
import { hall } from './hall';
import { Score } from './score';

/** the slider is even to the ear, not to the voltmeter */
const loudness = (v: number) => { const x = v < 0 ? 0 : v > 1 ? 1 : v; return Math.pow(x, 1.5); };

/**
 * A tenth of a second of silence, played muted, which needs no gesture. The browser's sound service starts with it, in the background. Without that the first
 * AudioContext starts it and holds the page for .2 to .5 s, in the middle of the first key press. Measured: 1 ms afterwards.
 */
function wakeDevice(): void {
  const n = RATE / 10, d = new DataView(new ArrayBuffer(44 + n * 2)), text = (at: number, t: string) => { for (let i = 0; i < t.length; i++) d.setUint8(at + i, t.charCodeAt(i)); };
  text(0, 'RIFF'); d.setUint32(4, 36 + n * 2, true); text(8, 'WAVEfmt '); d.setUint32(16, 16, true); d.setUint16(20, 1, true); d.setUint16(22, 1, true);
  d.setUint32(24, RATE, true); d.setUint32(28, RATE * 2, true); d.setUint16(32, 2, true); d.setUint16(34, 16, true); text(36, 'data'); d.setUint32(40, n * 2, true);
  const a = new Audio(URL.createObjectURL(new Blob([d], { type: 'audio/wav' }))); a.muted = true;
  void a.play().catch(() => { /* then the first key is a little slower */ }).finally(() => URL.revokeObjectURL(a.src));
}

export class Sound implements IAudio {
  readonly bank = new Bank();
  engine: Engine | null = null; director: Director | null = null;
  private w!: World; private ctx: AudioContext | null = null; private deaf = false; private volume = settings.volume; private style: StyleName = 'souls'; private building = false;
  /** the last change of the game's state. A key press both allows the sound and starts the entrance, its own sound must not get lost in between */
  private flow: { e: GameEvents['flow']; at: number } | null = null;

  async init(w: World): Promise<void> {
    this.attach(w); wakeDevice(); hall(); await this.bank.load(this.style);
  }
  /** listens to the world */
  attach(w: World): void {
    this.w = w; this.style = w.style; this.listen(w.events); onSetting(k => { if (k === 'volume') this.setVolume(settings.volume); });
  }
  async prepare(style: StyleName): Promise<void> { await this.bank.all(style); this.director?.join(style); }

  unlock(): void {
    if (this.deaf || document.hidden) return;
    if (!this.ctx) {
      // 'interactive' means 6 ms here. When the machine or its sound service is busy, that is full of holes: a loud crackle. 30 ms lost nothing under the same load (tools/qa/listen.mjs)
      try { this.ctx = new AudioContext({ sampleRate: RATE, latencyHint: .03 }); } catch (e) { this.deaf = true; console.warn('[audio] no sound on this machine:', e instanceof Error ? e.message : e); return; }
      // a hidden page plays nothing. The game stops its clock as well then
      document.addEventListener('visibilitychange', () => { if (document.hidden) void this.ctx!.suspend(); else void this.ctx!.resume(); });
      void this.build(this.ctx);
    }
    // 'suspended', or 'interrupted' in Safari after a phone call. If this is no gesture the browser accepts, the next one will do
    if (this.ctx.state !== 'running') void this.ctx.resume().catch(() => {});
  }

  /** puts the mixing desk on a context, live or offline (proof tool) */
  async build(ctx: BaseAudioContext): Promise<void> {
    if (this.building) return; this.building = true;
    try {
      await this.bank.load(this.style); const e = await Engine.create(ctx, this.bank, this.style);
      e.setStyle(this.style); e.out.gain.value = loudness(this.volume); this.engine = e;
      ctx.addEventListener('statechange', () => this.start()); this.start();
    } catch (err) { this.building = false; console.error('[audio]', err); }
  }
  /** from here on the game is heard: the desk is there, the browser lets us play, and the loading screen is gone */
  private start(): void {
    const { engine: e, w } = this; if (this.director || !e?.awake || w.flow === 'loading') return;
    this.director = new Director(w, e, new Score(e), () => ({ base: new Vector3(), tip: new Vector3() })); this.director.start();
    if (this.flow && performance.now() - this.flow.at < 500) this.director.on.flow?.(this.flow.e);
  }

  private listen(bus: EventBus): void {
    const names: (keyof GameEvents)[] = ['flow', 'style', 'lock', 'player:attack', 'player:whoosh', 'player:trail', 'player:block', 'player:guardbreak', 'player:parry', 'player:drink', 'player:step', 'player:exhausted', 'player:death',
      'boss:telegraph', 'boss:whoosh', 'boss:trail', 'boss:impact', 'boss:drag', 'boss:step', 'boss:stagger', 'boss:rise', 'boss:death', 'boss:phase', 'hit', 'shockwave', 'circlet:conjure', 'circlet:shoot', 'circlet:burst', 'reset', 'thud', 'gate', 'pause', 'ui:command', 'ui:move'];
    for (const k of names) bus.on(k, e => { (this.director?.on[k] as ((x: typeof e) => void) | undefined)?.(e); });
    bus.on('flow', e => { if (!this.director) { this.flow = { e, at: performance.now() }; this.start(); } });
    // the end of everything: it fades, and only then the sound device is let go
    bus.on('failure', () => { this.deaf = true; if (this.engine) glide(this.engine.out.gain, 0, this.engine.now, .12); setTimeout(() => void this.ctx?.suspend(), 700); });
  }

  setVolume(v: number): void { this.volume = v; if (this.engine) glide(this.engine.out.gain, loudness(v), this.engine.now, .03); }
  setStyle(style: StyleName): void { this.style = style; this.engine?.setStyle(style); }
  update(f: Frame): void { this.director?.update(f.realDt); }
}

export function createAudio(): IAudio { return new Sound(); }
