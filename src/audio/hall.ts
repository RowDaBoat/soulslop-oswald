/**
 * The sound of the room: an impulse response for a stone hall of about 21 x 25 m under a vault of 11 m, computed, not recorded.
 * First the early reflections of a box (image sources up to the second order), then a dense tail that dies faster the higher the pitch,
 * because air and rough stone swallow the treble.
 */
import { RATE } from './bank';

const C = 343;

/** RT60 in seconds for the four bands below 250 Hz, 250..1200, 1200..4500, above */
const DECAY = [2.9, 2.6, 1.7, .75];
const LEVEL = [.7, 1, .95, .7];
const EDGES = [250, 1200, 4500];

let made: AudioBuffer | null = null;
/** Takes about 20 ms the first time, so it is asked for during loading. The buffer belongs to no context. */
export function hall(): AudioBuffer { return made ??= impulse(RATE); }

function impulse(sr: number, seconds = 2.7, seed = 7): AudioBuffer {
  const n = Math.floor(seconds * sr), buf = new AudioBuffer({ numberOfChannels: 2, length: n, sampleRate: sr });
  let s = seed >>> 0; const rnd = () => { s = Math.imul(s ^ (s >>> 15), 0x2c1b3c6d) + 0x9e3779b9 | 0; let t = s; t ^= t >>> 13; t = Math.imul(t, 0x5bd1e995); t ^= t >>> 15; return (t >>> 0) / 2147483648 - 1; };
  for (let c = 0; c < 2; c++) {
    const d = buf.getChannelData(c);
    // tail: white noise split into bands by one-pole filters, every band with its own decay
    const a = EDGES.map(f => 1 - Math.exp(-2 * Math.PI * f / sr)), lp = [0, 0, 0], lp2 = [0, 0, 0], k = DECAY.map(t => Math.pow(10, -3 / (t * sr))), e = LEVEL.slice(), on = Math.floor(.014 * sr), build = .045 * sr;
    for (let i = on; i < n; i++) {
      const w = rnd(); let low = 0, v = 0;
      for (let b = 0; b < 3; b++) { lp[b] += (w - lp[b]) * a[b]; lp2[b] += (lp[b] - lp2[b]) * a[b]; v += (lp2[b] - low) * e[b]; low = lp2[b]; e[b] *= k[b]; }
      v += (w - low) * e[3]; e[3] *= k[3];
      d[i] = v * (1 - Math.exp(-(i - on) / build)) * .11;
    }
    // early reflections between the listener and somebody 6 m in front of him
    const W = [21, 11, 25], me = [10.5 + (c ? .35 : -.35), 1.9, 9], he = [10.5 + (c ? -.6 : .6), 1.6, 15];
    for (let x = -2; x <= 2; x++) for (let y = -2; y <= 2; y++) for (let z = -2; z <= 2; z++) {
      const order = Math.abs(x) + Math.abs(y) + Math.abs(z); if (!order || order > 3) continue;
      const p = [x, y, z].map((m, i) => m % 2 === 0 ? m * W[i] + he[i] : (m + 1) * W[i] - he[i]), r = Math.hypot(p[0] - me[0], p[1] - me[1], p[2] - me[2]);
      const at = (r - 6) / C * sr, g = Math.pow(.72, order) * 6 / r * (((x * 7 + y * 13 + z * 29) & 1) ? -.8 : 1), i0 = Math.floor(at); if (i0 < 0 || i0 + 24 >= n) continue;
      // rough stone smears every echo over half a millisecond
      for (let j = 0; j < 24; j++) d[i0 + j] += g * .1 * Math.exp(-j / 6) * (1 + .6 * rnd());
    }
    // No rumble below 45 Hz from the room, and a soft end. The level is set so that the hall gives back a voice or a blow exactly as loud as it went in:
    // then 'hall' in sounds.ts is the true share of the room. (Measured on noise that falls by 6 dB per octave above 600 Hz. White noise would be wrong,
    // the hall swallows the treble and would come out 8 dB too loud for everything that has a body.)
    let hp = 0, dull = 0, en = 0; const h = 1 - Math.exp(-2 * Math.PI * 45 / sr), a6 = 1 - Math.exp(-2 * Math.PI * 600 / sr), fade = Math.floor(.12 * sr);
    for (let i = 0; i < n; i++) { hp += (d[i] - hp) * h; d[i] -= hp; if (i > n - fade) d[i] *= (n - i) / fade; dull += (d[i] - dull) * a6; en += dull * dull; }
    const g = Math.sqrt(a6 / (2 - a6) / en); for (let i = 0; i < n; i++) d[i] *= g;
  }
  return buf;
}
