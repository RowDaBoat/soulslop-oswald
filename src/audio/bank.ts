/** Downloads and decodes. Knows where every variation of every sound lies inside its atlas. Nothing here needs a running AudioContext. */
import { request } from '../core/net';
import type { StyleName } from '../core/types';

/** [offset, length] in seconds inside the atlas. A third number: in loops the seconds of wrapped audio before the loop point, in swings the time of the loudest moment. */
export type Slice = [number, number, number?];
export interface TrackInfo {
  souls: string; retro: string;
  /** where playback begins, and the loop (seconds in the file). No loop: plays once */
  start: number; loop?: [number, number];
  /** seconds per beat, and where the first one lies */
  beat?: number; first?: number;
  /** seconds from the start to the great hit, so that it can meet the picture */
  peak?: number;
  /** decode at this sample rate instead of 48 kHz: dark sounds and chip music need no treble and less memory */
  rate?: Partial<Record<StyleName, number>>;
}
export interface Manifest {
  version: string;
  atlas: Record<StyleName, { file: string; sync: number }>;
  sounds: Record<string, Record<StyleName, Slice[]>>;
  tracks: Record<string, TrackInfo>;
}

export const RATE = 48000;

export class Bank {
  manifest!: Manifest;
  readonly atlas = {} as Record<StyleName, AudioBuffer>;
  /** what the decoder put in front of the real sound, in seconds. Differs between browsers, measured on a click at the start of every atlas */
  readonly shift = { souls: 0, retro: 0 } as Record<StyleName, number>;
  readonly tracks = new Map<string, AudioBuffer>();
  private index: Promise<Manifest> | null = null;
  private readonly looks = new Map<StyleName, Promise<void>>(); private readonly waiting = new Map<string, Promise<void>>();

  /** One look, asked twice it is loaded once. Resolves when its effects are ready, its music goes on loading behind that, see ready() and all() */
  load(style: StyleName): Promise<void> {
    let p = this.looks.get(style); if (!p) this.looks.set(style, p = this.fetch(style)); return p;
  }
  private async fetch(style: StyleName): Promise<void> {
    const m = this.manifest = await (this.index ??= request('audio/audio.json').then(r => r.json() as Promise<Manifest>));
    for (const [id, t] of Object.entries(m.tracks)) {
      const key = `${id}.${style}`;
      this.waiting.set(key, this.decode(t[style], t.rate?.[style]).then(b => { this.tracks.set(key, b); }, e => { console.error('[audio] track', key, e); }));
    }
    const b = await this.decode(m.atlas[style].file); this.atlas[style] = b; this.shift[style] = click(b) - m.atlas[style].sync;
  }
  /** resolves when this track is here in this look, or has failed */
  async ready(id: string, style: StyleName): Promise<void> { await this.load(style); await this.waiting.get(`${id}.${style}`); }
  /** effects and music of one look */
  async all(style: StyleName): Promise<void> { await this.load(style); await Promise.all(Object.keys(this.manifest.tracks).map(id => this.waiting.get(`${id}.${style}`))); }

  private async decode(file: string, rate = RATE): Promise<AudioBuffer> {
    const data = await (await request('audio/' + file)).arrayBuffer();
    // an offline context decodes without waiting for a user gesture
    return new OfflineAudioContext(1, 1, rate).decodeAudioData(data);
  }
}

/** time of the sync click, the first loud sample of the file */
function click(b: AudioBuffer): number {
  const d = b.getChannelData(0), n = Math.min(d.length, b.sampleRate * .3); let top = 0, at = 0;
  for (let i = 0; i < n; i++) { const a = Math.abs(d[i]); if (a > top) { top = a; at = i; } }
  return at / b.sampleRate;
}
