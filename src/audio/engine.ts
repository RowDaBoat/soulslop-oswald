/**
 * The mixing desk. Works on a real AudioContext in the game and on an OfflineAudioContext in the proof tool, so what is measured is what is heard.
 *
 *   voice (source > air low-pass > gain > pan) --+--> look bus (souls | retro > crusher) --+
 *                                                +--> look room (stone hall | short echo) --+--> effects > low-pass > effects bus --+
 *   music, both looks in step --> look gains --> duck --> low-pass --> music bus ------------------------------------------------------+--> limiter > volume
 *   ambience, both looks       --> look gains --> ambience bus -----------------------------------------------------------------------+
 *   interface --------------------------------------------------------------------------------------------------------------------------+
 *
 * Music, ambience and loops run in both looks all the time, a swap only moves gains: nothing is loaded, started or stopped. A single sound belongs to the
 * look it was started in and rings out, so the clang of a parry is not cut off when the player presses F1 in the middle of it.
 */
import type { StyleName } from '../core/types';
import type { Bank } from './bank';
import { hall } from './hall';
import { SOUNDS, type SoundDef, type SoundId } from './sounds';
import { loadWorklets } from './worklets';

export interface Spot { x: number; y: number; z: number }
export interface PlayOptions {
  /** world position. Left out: right at the listener (the knight's own body, the interface) */ at?: Spot;
  /** keep the reference to 'at' and follow it while it moves */ follow?: boolean;
  /** dB on top of the table */ db?: number;
  /** semitones on top of the table */ pitch?: number;
  /** seconds from now */ delay?: number;
  /** take this variation instead of drawing one */ index?: number;
  /** its loudest moment falls so many seconds from now: starts later, or a little faster and not from the very beginning. For sounds that know their loudest moment */ meet?: number;
}
export interface Loop { stop(fade?: number): void; level(db: number, tau?: number): void; pitch(semitones: number, tau?: number): void; readonly alive: boolean }

interface Voice {
  id: SoundId; def: SoundDef; style: StyleName; src: AudioBufferSourceNode; /** fades loops in and out, and softens a start in the middle */ env: GainNode | null; air: BiquadFilterNode | null; gain: GainNode; pan: StereoPannerNode | null; send: GainNode | null;
  t0: number; end: number; level: number; at: Spot | null; follow: boolean; loop: boolean; dead: boolean;
}
type Styled<T> = Record<StyleName, T>;

export const STYLES: readonly StyleName[] = ['souls', 'retro'];
const VOICES = 36, SWAP = .022;                                         // SWAP: time constant of the look change, done after about 90 ms
export const db = (x: number) => Math.pow(10, x / 20);
const semi = (x: number) => Math.pow(2, x / 12);

/** moves a parameter towards v with time constant tau, whatever it was doing */
export function glide(p: AudioParam, v: number, t: number, tau: number): void {
  p.cancelScheduledValues(t);
  if (tau <= 0) p.setValueAtTime(v, t); else p.setTargetAtTime(v, t, tau);
}

export class Engine {
  readonly music: Styled<GainNode>; readonly ambience: Styled<GainNode>;
  readonly musicBus: GainNode; readonly ambienceBus: GainNode; readonly sfxBus: GainNode; readonly uiBus: GainNode;
  readonly musicTone: BiquadFilterNode; readonly sfxTone: BiquadFilterNode;
  /** everything after the limiter, for meters and recorders */
  readonly out: GainNode;
  style: StyleName;
  /** how many sounds were started, by name. For tests */
  readonly count: Record<string, number> = {};
  /** entrances of the two looks: straight, and into the room. Loops pass a gate of their look before */
  private readonly dry: Styled<GainNode>; private readonly room: Styled<GainNode>; private readonly gate: Styled<GainNode>; private readonly gateRoom: Styled<GainNode>;
  private readonly duckGain: GainNode; private readonly world: GainNode;
  private readonly voices: Voice[] = []; private readonly bags = new Map<string, { left: number[]; last: number }>(); private readonly lastStart = new Map<SoundId, number>();
  private duckTo = 1; private duckEnd = 0; private seed = 1234567;
  // listener: ears between camera and knight, turned like the camera
  private lx = 0; private lz = 0; private ly = 1.6; private cx = 0; private cz = 0; private rx = 1; private rz = 0; private fx = 0; private fz = 1;

  /** use Engine.create */
  private constructor(readonly ctx: BaseAudioContext, readonly bank: Bank, style: StyleName, worklets: boolean) {
    const g = (v = 1) => { const n = ctx.createGain(); n.gain.value = v; return n; };
    const tone = () => { const f = ctx.createBiquadFilter(); f.type = 'lowpass'; f.frequency.value = 20000; f.Q.value = .5; return f; };
    this.style = style;
    const on = (s: StyleName) => s === style ? 1 : 0, pair = (): Styled<GainNode> => ({ souls: g(on('souls')), retro: g(on('retro')) }), both = (): Styled<GainNode> => ({ souls: g(1), retro: g(1) });

    // master
    this.out = g(1); this.out.connect(ctx.destination);
    const sum = g(db(1.5));                                               // the limiter takes the last peaks of the greatest blows, nothing else
    if (worklets) {
      const lim = new AudioWorkletNode(ctx, 'oswald-limiter', { numberOfInputs: 1, numberOfOutputs: 1, outputChannelCount: [2], channelCount: 2, channelCountMode: 'explicit', processorOptions: { ceiling: .8, lookahead: .005 } });
      sum.connect(lim).connect(this.out);
    } else {
      const c = ctx.createDynamicsCompressor(); c.threshold.value = -8; c.knee.value = 4; c.ratio.value = 20; c.attack.value = .002; c.release.value = .16;
      sum.connect(c).connect(g(.8)).connect(this.out);
    }

    // effects
    this.dry = both(); this.room = both(); this.gate = pair(); this.gateRoom = pair(); this.world = g(1); this.sfxTone = tone(); this.sfxBus = g(1);
    for (const s of STYLES) { this.gate[s].connect(this.dry[s]); this.gateRoom[s].connect(this.room[s]); }
    this.world.connect(this.sfxTone).connect(this.sfxBus).connect(sum);
    this.dry.souls.connect(this.world);
    const stone = ctx.createConvolver(); stone.normalize = false; stone.buffer = hall();
    this.room.souls.connect(stone).connect(this.world);
    // the arcade board: a coarse converter and one short echo
    const chip = g(1.2), echo = ctx.createDelay(.5), again = g(.32), dull = ctx.createBiquadFilter(); echo.delayTime.value = .118; dull.type = 'lowpass'; dull.frequency.value = 3800;
    this.dry.retro.connect(chip); this.room.retro.connect(echo).connect(dull).connect(again).connect(echo); dull.connect(chip);
    if (worklets) chip.connect(new AudioWorkletNode(ctx, 'oswald-crush', { numberOfInputs: 1, numberOfOutputs: 1, outputChannelCount: [2], channelCount: 2, channelCountMode: 'explicit', processorOptions: { rate: 22050, bits: 10 } })).connect(this.world);
    else chip.connect(this.world);

    // music and ambience
    this.music = pair(); this.duckGain = g(1); this.musicTone = tone(); this.musicBus = g(1);
    this.music.souls.connect(this.duckGain); this.music.retro.connect(this.duckGain); this.duckGain.connect(this.musicTone).connect(this.musicBus).connect(sum);
    this.ambience = pair(); this.ambienceBus = g(1); this.ambience.souls.connect(this.ambienceBus); this.ambience.retro.connect(this.ambienceBus); this.ambienceBus.connect(sum);
    this.uiBus = g(1); this.uiBus.connect(sum);
  }
  static async create(ctx: BaseAudioContext, bank: Bank, style: StyleName): Promise<Engine> { return new Engine(ctx, bank, style, await loadWorklets(ctx)); }

  get now() { return this.ctx.currentTime; }
  /** A sleeping context would save up everything and play it at once on waking. An offline one is only halted between two frames. */
  get awake() { return this.ctx.state === 'running' || this.ctx instanceof OfflineAudioContext; }
  private random() { this.seed = Math.imul(this.seed, 1664525) + 1013904223 | 0; return (this.seed >>> 0) / 4294967296; }
  /** -1..1 */
  private swing() { return this.random() * 2 - 1; }

  /* ---------------------------------------------------------------- play */

  play(id: SoundId, o?: PlayOptions): boolean { return this.start(id, this.style, o, false) !== null; }

  /** starts a loop in both looks at once, so that a swap in the middle of it has no gap */
  loop(id: SoundId, o?: PlayOptions & { fade?: number }): Loop {
    const fade = o?.fade ?? .08, v = STYLES.map(s => this.start(id, s, o, true, fade)).filter(x => x !== null), ctx = this.ctx;
    let alive = v.length > 0;
    return {
      get alive() { return alive; },
      stop: (f = .12) => { if (!alive) return; alive = false; for (const x of v) this.end(x, f); },
      level: (d, tau = .05) => { const t = ctx.currentTime; for (const x of v) { x.level = db(x.def.db + d); if (!x.at) { glide(x.gain.gain, x.level, t, tau); if (x.send) glide(x.send.gain, x.level * x.def.hall!, t, tau); } } },
      pitch: (s, tau = .08) => { const t = ctx.currentTime; for (const x of v) glide(x.src.playbackRate, semi(s), t, tau); },
    };
  }

  private start(id: SoundId, style: StyleName, o: PlayOptions | undefined, loop: boolean, fade = 0): Voice | null {
    if (!this.awake) return null;
    const ctx = this.ctx, def: SoundDef = SOUNDS[id], buf = this.bank.atlas[style], slices = this.bank.manifest?.sounds[id]?.[style], t1 = ctx.currentTime + (o?.delay ?? 0);
    if (!buf || !slices?.length) return null;
    if (def.gap && !loop && t1 - (this.lastStart.get(id) ?? -9) < def.gap) return null;
    this.makeRoom(id, def, style, loop);
    this.lastStart.set(id, t1); if (!loop || style === this.style) this.count[id] = (this.count[id] ?? 0) + 1;

    const [off, len, mark = 0] = slices[o?.index ?? this.draw(id + style, slices.length)], from = off + this.bank.shift[style];
    const src = ctx.createBufferSource(), gain = ctx.createGain(); src.buffer = buf;
    let rate = semi((o?.pitch ?? 0) + (def.pitch ? def.pitch * this.swing() : 0)), t = t1, skip = 0;
    if (o?.meet !== undefined && !loop && mark) {
      if (mark / rate > o.meet) rate *= Math.min(1.25, mark / rate / Math.max(.01, o.meet));
      const d = o.meet - mark / rate; if (d > 0) t += d; else skip = -d * rate;
    }
    src.playbackRate.value = rate;
    const v: Voice = {
      id, def, style, src, env: null, air: null, gain, pan: null, send: null, t0: t, end: loop ? Infinity : t + (len - skip) / rate,
      level: db(def.db + (o?.db ?? 0) + (def.vary ? def.vary * this.swing() : 0)), at: o?.at ? (o.follow ? o.at : { x: o.at.x, y: o.at.y, z: o.at.z }) : null, follow: !!o?.follow, loop, dead: false,
    };
    const ui = def.bus === 'ui'; let tail: AudioNode = src;
    if (skip) { v.env = ctx.createGain(); v.env.gain.setValueAtTime(0, t); v.env.gain.linearRampToValueAtTime(1, t + .008); tail = tail.connect(v.env); }
    if (loop) { v.env = ctx.createGain(); v.env.gain.setValueAtTime(0, t); v.env.gain.setTargetAtTime(1, t, Math.max(.004, fade / 3)); tail = tail.connect(v.env); }
    if (v.at) { v.air = ctx.createBiquadFilter(); v.air.type = 'lowpass'; v.air.Q.value = .4; for (const p of [v.air.frequency, v.air.Q, v.air.gain, v.air.detune]) p.automationRate = 'k-rate'; tail = tail.connect(v.air); }
    if (def.hall && !ui) { v.send = ctx.createGain(); tail.connect(v.send).connect(loop ? this.gateRoom[style] : this.room[style]); }
    tail = tail.connect(gain); if (v.at) { v.pan = ctx.createStereoPanner(); v.pan.pan.automationRate = 'k-rate'; tail = tail.connect(v.pan); }
    tail.connect(ui ? this.uiBus : loop ? this.gate[style] : this.dry[style]);
    if (v.at) this.place(v, t, 0); else { gain.gain.setValueAtTime(v.level, t); v.send?.gain.setValueAtTime(v.level * def.hall!, t); }
    if (loop) { src.loop = true; src.loopStart = from + mark; src.loopEnd = from + mark + len; src.start(t, from + mark + this.random() * len); }
    else src.start(t, from + skip, len - skip);
    src.onended = () => this.drop(v);
    this.voices.push(v); return v;
  }

  /** a shuffled bag per sound: every variation comes once before one comes back, and never the same twice in a row */
  private draw(key: string, n: number): number {
    if (n === 1) return 0;
    let b = this.bags.get(key); if (!b) this.bags.set(key, b = { left: [], last: -1 });
    if (!b.left.length) {
      for (let i = 0; i < n; i++) b.left.push(i);
      for (let i = n - 1; i > 0; i--) { const j = Math.floor(this.random() * (i + 1)), x = b.left[i]; b.left[i] = b.left[j]; b.left[j] = x; }
      if (b.left[n - 1] === b.last) { b.left[n - 1] = b.left[0]; b.left[0] = b.last; }
    }
    return b.last = b.left.pop()!;
  }

  private makeRoom(id: SoundId, def: SoundDef, style: StyleName, loop: boolean): void {
    let same = 0, oldest: Voice | null = null, weakest: Voice | null = null, n = 0;
    for (const v of this.voices) {
      if (v.dead) continue;
      if (!v.loop) { n++; if (!weakest || (v.def.prio ?? 0) < (weakest.def.prio ?? 0) || ((v.def.prio ?? 0) === (weakest.def.prio ?? 0) && v.t0 < weakest.t0)) weakest = v; }
      if (v.id === id && v.style === style) { same++; if (!oldest || v.t0 < oldest.t0) oldest = v; }
    }
    if (oldest && same >= (def.max ?? 4)) this.end(oldest, .05);
    else if (!loop && n >= VOICES && weakest) this.end(weakest, .03);
  }

  private end(v: Voice, fade: number): void {
    if (v.dead) return; v.dead = true; const t = this.ctx.currentTime;
    if (v.env) glide(v.env.gain, 0, t, fade / 4); else { glide(v.gain.gain, 0, t, fade / 4); if (v.send) glide(v.send.gain, 0, t, fade / 4); }
    try { v.src.stop(t + fade * 1.4 + .01); } catch { /* it has not begun */ }
  }
  private drop(v: Voice): void {
    v.dead = true; const i = this.voices.indexOf(v); if (i >= 0) { this.voices[i] = this.voices[this.voices.length - 1]; this.voices.pop(); }
    v.src.disconnect(); v.env?.disconnect(); v.air?.disconnect(); v.gain.disconnect(); v.pan?.disconnect(); v.send?.disconnect();
  }
  /** all voices of one sound die away */
  hush(id: SoundId, fade: number): void { for (const v of this.voices) if (v.id === id) this.end(v, fade); }
  /** everything that sounds dies away quickly: battle restart */
  silence(fade = .15, loops = false): void { for (const v of this.voices) if (loops || !v.loop) this.end(v, fade); }
  /** is this sound still ringing? */
  sounding(id: SoundId): boolean { const t = this.now; for (const v of this.voices) if (v.id === id && !v.dead && v.end > t) return true; return false; }
  get active() { return this.voices.length; }

  /* ------------------------------------------------------------- position */

  /** @param e the camera's world matrix  @param p the knight. The ears sit between both: what is near him sounds near, left and right are those of the picture */
  listen(e: ArrayLike<number>, p: Spot | null): void {
    this.cx = e[12]; this.cz = e[14]; const k = p ? .55 : 0; this.lx = e[12] + ((p?.x ?? 0) - e[12]) * k; this.ly = p ? 1.6 : e[13]; this.lz = e[14] + ((p?.z ?? 0) - e[14]) * k;
    let l = Math.hypot(e[0], e[2]) || 1; this.rx = e[0] / l; this.rz = e[2] / l; l = Math.hypot(e[8], e[10]) || 1; this.fx = -e[8] / l; this.fz = -e[10] / l;
  }

  private place(v: Voice, t: number, tau: number): void {
    const s = v.at!, def = v.def, dx = s.x - this.lx, dy = s.y - this.ly, dz = s.z - this.lz, d = Math.hypot(dx, dy, dz), near = def.near ?? 6;
    const px = s.x - this.cx, pz = s.z - this.cz, pd = Math.hypot(px, pz) || 1e-3, side = (px * this.rx + pz * this.rz) / pd, front = (px * this.fx + pz * this.fz) / pd;
    const fall = near / (near + (def.roll ?? .8) * Math.max(0, d - near)), behind = front < 0 ? -front : 0;
    // very near sources are not hard left or right, and nothing ever leaves one ear completely
    const pan = side * .78 * Math.min(1, pd / 2.5), g = v.level * fall * (1 - .22 * behind);
    // the hall answers with much the same level wherever the sound is, so distance makes it relatively wetter
    const wet = v.level * (def.hall ?? 0) * Math.sqrt(fall), cut = Math.max(2200, 20000 * Math.exp(-.05 * Math.max(0, d - 5)) * (1 - .4 * behind));
    if (tau > 0) { v.gain.gain.setTargetAtTime(g, t, tau); v.pan!.pan.setTargetAtTime(pan, t, tau); v.air!.frequency.setTargetAtTime(cut, t, tau); v.send?.gain.setTargetAtTime(wet, t, tau); }
    else { v.gain.gain.setValueAtTime(g, t); v.pan!.pan.setValueAtTime(pan, t); v.air!.frequency.setValueAtTime(cut, t); v.send?.gain.setValueAtTime(wet, t); }
  }

  /** The filters and the panning follow in steps of 128 samples, which nobody hears: worked out for every sample they cost more than all the rest together.
   *  Once per frame: moving sounds move, long ones follow the turning camera */
  update(): void {
    const t = this.now;
    for (let i = 0; i < this.voices.length; i++) {
      const v = this.voices[i]; if (v.dead || !v.at || t < v.t0 + .02) continue;
      if (v.follow || v.loop || v.end - t > .25) this.place(v, t, v.follow ? .025 : .06);
    }
  }

  /* ------------------------------------------------------------ whole mix */

  setStyle(s: StyleName): void {
    if (s === this.style) return; this.style = s; const t = this.now;
    for (const k of STYLES) for (const n of [this.gate[k], this.gateRoom[k], this.music[k], this.ambience[k]]) glide(n.gain, k === s ? 1 : 0, t, SWAP);
  }
  /** the music steps back for a big hit. @param depth dB (negative)  @param hold seconds  @param release seconds until it is back */
  duck(depth: number, hold: number, release: number, delay = 0): void {
    const t = this.now + delay, d = db(depth), g = this.duckGain.gain, busy = t < this.duckEnd;
    if (busy && d > this.duckTo) return;                                 // a deeper one is still running
    this.duckTo = d; this.duckEnd = t + hold + release * .5;
    g.cancelScheduledValues(t); g.setTargetAtTime(d, t, .012); g.setTargetAtTime(1, t + hold, release / 3);
  }
  /** game time stands still: what belongs to the world holds its breath */
  hold(on: boolean): void { glide(this.world.gain, on ? 0 : 1, this.now, on ? .05 : .03); }
}
