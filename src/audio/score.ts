/**
 * What plays in the background: the dungeon, the two parts of the battle music, the stings. Every track exists in both looks. Both run at the same
 * time from the same moment with the same loop points, so the swap lands on the same beat.
 */
import type { FlowState, StyleName } from '../core/types';
import { STYLES, db, glide, type Engine } from './engine';

type Styled<T> = Record<StyleName, T>;
interface Playing { id: TrackId; t0: number; /** where in the file it began at t0 */ from: number; bus: Styled<GainNode>; parts: Partial<Styled<{ src: AudioBufferSourceNode; fade: GainNode }>> }

/** levels in dB. The files are all mastered to the same loudness per kind */
const LEVEL = { battle: -2, rage: -2, victory: 1, defeat: -3, dungeon: 0 } as const;
type TrackId = keyof typeof LEVEL;

export class Score {
  private battle: Playing | null = null; private dungeon: Playing | null = null; private ending: Playing | null = null; private raging = false;
  private wanted: TrackId | null = null;
  private tone = 20000; private bright = 20000; private paused = false; private fallen = false; private fear = 0;
  /** Oswald roars: until this moment the music lies under a lid, which lifts for so many seconds before it */
  private lid = 0; private lift = 1;

  constructor(private e: Engine) {}

  /* ----------------------------------------------------------------- tracks */

  /** @param skip seconds left out at the beginning  @param push dB louder for the first two seconds or so */
  private begin(id: TrackId, at: number, bus: Styled<GainNode>, { fadeIn = 0, skip = 0, push = 0 } = {}): Playing | null {
    const info = this.e.bank.manifest?.tracks[id]; if (!info) return null;
    const p: Playing = { id, t0: at, from: info.start + skip, bus, parts: {} }, v = db(LEVEL[id]);
    for (const s of STYLES) {
      const g = this.part(p, s, at, p.from)?.gain; if (!g) continue;
      if (fadeIn > 0) { g.setValueAtTime(0, at); g.setTargetAtTime(v * db(push), at, fadeIn / 3); } else g.setValueAtTime(v * db(push), at);
      if (push) g.setTargetAtTime(v, at + 1.2, 1.4);
    }
    return Object.keys(p.parts).length ? p : null;
  }
  /** one look of a track, from this second of the file on */
  private part(p: Playing, s: StyleName, at: number, from: number): GainNode | null {
    const { ctx, bank } = this.e, b = bank.tracks.get(`${p.id}.${s}`), info = bank.manifest.tracks[p.id], lag = bank.shift[s]; if (!b || from + lag >= b.duration) return null;
    const src = ctx.createBufferSource(), fade = ctx.createGain(); src.buffer = b;
    if (info.loop) { src.loop = true; src.loopStart = info.loop[0] + lag; src.loopEnd = info.loop[1] + lag; }
    src.connect(fade).connect(p.bus[s]); src.start(at, from + lag); src.onended = () => { src.disconnect(); fade.disconnect(); };
    p.parts[s] = { src, fade }; return fade;
  }
  private finish(p: Playing | null, at: number, fade: number): void {
    for (const x of Object.values(p?.parts ?? {})) { x.fade.gain.cancelScheduledValues(at); x.fade.gain.setTargetAtTime(0, at, fade / 4); try { x.src.stop(at + fade * 1.6 + .05); } catch { /* already over */ } }
  }
  /** where in its file a track is at the time t */
  private place(p: Playing, t: number): number {
    const i = this.e.bank.manifest.tracks[p.id], pos = p.from + (t - p.t0); return i.loop && pos > i.loop[1] ? i.loop[0] + (pos - i.loop[0]) % (i.loop[1] - i.loop[0]) : pos;
  }
  /** the music of a look has arrived while something is playing: it falls in on the same beat */
  join(s: StyleName): void {
    for (const p of [this.battle, this.dungeon, this.ending]) if (p && !p.parts[s]) { const at = Math.max(this.e.now + .05, p.t0); this.part(p, s, at, this.place(p, at))?.gain.setValueAtTime(db(LEVEL[p.id]), at); }
  }

  /* ------------------------------------------------------------------- battle */

  /** The knight is free to move and the bar with the name appears: the march begins with its first great blow, the breath before it is left out. A file that is still on its way comes in as soon as it has arrived */
  fight(): void {
    if (this.wanted === 'battle') return;
    this.endStings(.3); this.stopBattle(.2); this.raging = this.fallen = false; this.lid = 0; this.wanted = 'battle';
    this.when('battle', () => { this.battle ??= this.begin('battle', this.e.now + .02, this.e.music, { fadeIn: .03, skip: Math.max(0, (this.e.bank.manifest.tracks.battle.first ?? 0) - .09), push: 3.5 }); });
  }
  /**
   * Oswald is below half. He draws breath, and the march sinks away under his roar. The choir swells, its first chord falls together with his mace.
   * @param chord seconds from now until the mace strikes. Unknown, or the file comes too late for it: the chord falls on the next strong beat of the march
   */
  rage(chord?: number): void {
    if (this.raging) return; this.raging = true; this.wanted = 'rage'; const strikes = chord === undefined ? 0 : this.e.now + chord;
    this.when('rage', () => {
      const lead = this.lead('rage'), now = this.e.now, own = strikes - lead > now, at = own ? strikes : this.nextBeat(now + lead + .03, 2);
      if (own) { this.lid = strikes; this.lift = lead; this.finish(this.battle, now + .1, (strikes - lead - now) * 1.5); } else this.finish(this.battle, at - .02, .35);
      this.battle = this.begin('rage', at - lead, this.e.music);
    });
  }
  /** seconds from the beginning of a track to its great hit */
  lead(id: TrackId): number { return this.e.bank.manifest?.tracks[id]?.peak ?? 0; }
  private nextBeat(t: number, every: number): number {
    const p = this.battle, i = p && this.e.bank.manifest.tracks[p.id]; if (!p || !i || !i.beat) return t;
    const step = i.beat * every, phase = ((this.place(p, t) - (i.first ?? 0)) % step + step) % step; return t + step - phase;
  }
  private stopBattle(fade: number): void { this.finish(this.battle, this.e.now, fade); this.battle = null; this.wanted = null; }
  private endStings(fade: number): void { this.finish(this.ending, this.e.now, fade); this.ending = null; }
  /** as soon as this track is here in the look that is shown. The other one may come later, see join() */
  private when(id: TrackId, go: () => void): void {
    const { bank, style } = this.e; if (bank.tracks.has(`${id}.${style}`)) { go(); return; }
    void bank.ready(id, style).then(() => { if (this.wanted === id) go(); });
  }

  /* --------------------------------------------------------------------- flow */

  enter(state: FlowState, prev: FlowState): void {
    const now = this.e.now;
    switch (state) {
      case 'loading': break;
      case 'title': case 'intro':
        this.fallen = false; this.lid = 0; this.stopBattle(.8); if (prev !== 'title') this.endStings(1.2); this.room(0, 1.5); break;
      case 'fight': this.fight(); this.room(-6, 1.2); break;
      // both endings begin with silence. Their music comes later, see sting()
      case 'victory': this.lid = 0; this.stopBattle(.6); this.endStings(.3); this.room(-3, 2); break;
      case 'defeat': this.lid = 0; this.fallen = true; this.finish(this.battle, now + .1, 1.4); this.battle = null; this.wanted = null; this.endStings(.3); this.room(-3, 2); break;
      case 'retry_prompt': this.fallen = false; this.room(0, 3); break;
    }
  }
  /** the music of an ending. Its great hit falls so many seconds from now, and for it the world comes up from under the water again */
  sting(id: 'victory' | 'defeat', hit: number): void {
    const wait = hit - this.lead(id); this.fallen = false; this.endStings(.3); this.ending = this.begin(id, this.e.now + Math.max(.02, wait), this.e.music, { skip: Math.max(0, -wait) });
  }
  /** everything stops at once, a new battle is being set up */
  reset(): void { this.stopBattle(.35); this.endStings(.6); this.raging = this.fallen = false; this.lid = 0; }

  /** level of the dungeon in dB */
  private room(level: number, tau: number): void {
    const t = this.e.now;
    if (!this.dungeon) {
      const { bank, style } = this.e;
      if (bank.tracks.has(`dungeon.${style}`)) this.dungeon = this.begin('dungeon', t + .02, this.e.ambience, { fadeIn: 2.5 });
      else void bank.ready('dungeon', style).then(() => { if (!this.dungeon && bank.tracks.has(`dungeon.${style}`)) this.room(level, tau); });
    }
    glide(this.e.ambienceBus.gain, db(level), t, tau / 3);
  }

  /* --------------------------------------------------------------------- tone */

  pause(on: boolean): void { this.paused = on; glide(this.e.musicBus.gain, on ? db(-9) : 1, this.e.now, on ? .12 : .08); }
  /** @param fear 0..1 how close to death the knight is */
  update(fear: number): void {
    this.fear += (fear - this.fear) * .06; const souls = this.e.style === 'souls';
    // the world sinks under water: first the music, a little of everything else
    let m = 20000 * Math.pow(.075, this.fear * (souls ? 1 : .35)), s = 20000 * Math.pow(.5, this.fear * (souls ? 1 : 0));
    if (this.paused) m = Math.min(m, 700); if (this.fallen) { m = Math.min(m, 420); s = Math.min(s, 5200); }
    const t = this.e.now, left = this.lid - t; if (left > 0) m = Math.min(m, 450 * Math.pow(44, Math.max(0, 1 - left / this.lift) ** 2));
    if (Math.abs(m / this.tone - 1) > .02) { this.tone = m; glide(this.e.musicTone.frequency, m, t, this.fallen ? .45 : .09); }
    if (Math.abs(s / this.bright - 1) > .02) { this.bright = s; glide(this.e.sfxTone.frequency, s, t, .12); }
  }
}
