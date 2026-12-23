/**
 * The two processors that run on the audio thread. They live in a string because a worklet module is loaded by URL: a Blob URL needs no extra
 * request and no bundler setup. Plain JavaScript, no allocation inside process().
 */
const SOURCE = /* js */ `
/** Look-ahead peak limiter. Nothing leaves above 'ceiling' (linear), the picture is 5 ms late, which nobody notices. */
class OswaldLimiter extends AudioWorkletProcessor {
  static get parameterDescriptors() { return [{ name: 'gain', defaultValue: 1, minValue: 0, maxValue: 8, automationRate: 'k-rate' }]; }
  constructor(o) {
    super();
    const p = o.processorOptions || {}; this.ceil = p.ceiling || .84; const N = this.N = Math.max(16, Math.round((p.lookahead || .005) * sampleRate));
    this.dl = new Float32Array(N); this.dr = new Float32Array(N); this.box = new Float32Array(N).fill(1); this.sum = N; this.i = 0;
    this.qv = new Float32Array(N + 2); this.qt = new Float64Array(N + 2); this.qh = 0; this.qn = 0; this.t = 0;      // monotonic queue: lowest gain within the window
    this.g = 1; this.fast = 1 - Math.exp(-1 / (.09 * sampleRate)); this.slow = 1 - Math.exp(-1 / (.6 * sampleRate)); this.floor = 1; this.last = 1;
  }
  process(inputs, outputs, params) {
    const inp = inputs[0], out = outputs[0]; if (!inp || !inp.length) return true;
    const L = inp[0], R = inp[1] || inp[0], A = out[0], B = out[1] || out[0], N = this.N, M = N + 2, qv = this.qv, qt = this.qt, box = this.box, dl = this.dl, dr = this.dr, ceil = this.ceil;
    const g1 = params.gain[0], g0 = this.last, step = (g1 - g0) / L.length; this.last = g1;
    for (let k = 0; k < L.length; k++) {
      const v = g0 + step * (k + 1), l = L[k] * v, r = R[k] * v, a = Math.max(Math.abs(l), Math.abs(r)), need = a > ceil ? ceil / a : 1, t = this.t++;
      while (this.qn > 0 && qv[(this.qh + this.qn - 1) % M] >= need) this.qn--;
      const e = (this.qh + this.qn) % M; qv[e] = need; qt[e] = t; this.qn++;
      if (qt[this.qh] <= t - N) { this.qh = (this.qh + 1) % M; this.qn--; }
      const low = qv[this.qh];
      // two releases: quick after single hits, slow when it is loud for longer, so that a drum does not make the music pump
      this.floor += (Math.min(low, this.g) - this.floor) * this.slow;
      this.g = low < this.g ? low : this.g + (Math.min(low, .5 + .5 * this.floor) - this.g) * this.fast;
      if (this.g > low) this.g = low;
      const i = this.i; this.sum += this.g - box[i]; box[i] = this.g; const y = Math.min(this.sum / N, 1);
      A[k] = dl[i] * y; B[k] = dr[i] * y; dl[i] = l; dr[i] = r; this.i = i + 1 === N ? 0 : i + 1;
    }
    // the running sum collects rounding errors, start it afresh now and then
    if ((this.t & 0xffff) < 128) { let s = 0; for (let j = 0; j < N; j++) s += box[j]; this.sum = s; }
    return true;
  }
}
/** A converter of 1997: holds every sample for a while and knows only so many levels. */
class OswaldCrush extends AudioWorkletProcessor {
  constructor(o) { super(); const p = o.processorOptions || {}; this.step = (p.rate || 22050) / sampleRate; this.q = Math.pow(2, (p.bits || 10) - 1); this.ph = 1; this.l = 0; this.r = 0; this.al = 0; this.ar = 0; }
  process(inputs, outputs) {
    const inp = inputs[0], out = outputs[0], A = out[0], B = out[1] || out[0]; if (!inp || !inp.length) { this.l = this.r = 0; return true; }
    const L = inp[0], R = inp[1] || inp[0], q = this.q;
    for (let k = 0; k < L.length; k++) {
      this.al += (L[k] - this.al) * .62; this.ar += (R[k] - this.ar) * .62; this.ph += this.step;
      if (this.ph >= 1) { this.ph -= 1; this.l = Math.round(this.al * q) / q; this.r = Math.round(this.ar * q) / q; }
      A[k] = this.l; B[k] = this.r;
    }
    return true;
  }
}
/** Only for the proof tools: hands over everything it hears. */
class OswaldTape extends AudioWorkletProcessor {
  constructor() { super(); this.n = 0; this.b = new Float32Array(16384); this.on = true; this.port.onmessage = () => { this.on = false; this.port.postMessage(this.b.slice(0, this.n)); this.port.postMessage(null); }; }
  process(inputs) {
    const inp = inputs[0]; if (!this.on) return false; if (!inp || !inp.length) { this.n += 256; if (this.n >= this.b.length) { this.port.postMessage(this.b.slice()); this.n = 0; this.b.fill(0); } return true; }
    const L = inp[0], R = inp[1] || inp[0];
    for (let k = 0; k < L.length; k++) { this.b[this.n++] = L[k]; this.b[this.n++] = R[k]; }
    if (this.n >= this.b.length) { this.port.postMessage(this.b.slice()); this.n = 0; this.b.fill(0); }
    return true;
  }
}
registerProcessor('oswald-limiter', OswaldLimiter); registerProcessor('oswald-crush', OswaldCrush); registerProcessor('oswald-tape', OswaldTape);
`;

/** false when the browser has no worklets (insecure origin): the engine then uses the built-in compressor */
export async function loadWorklets(ctx: BaseAudioContext): Promise<boolean> {
  if (!ctx.audioWorklet) return false;
  const url = URL.createObjectURL(new Blob([SOURCE], { type: 'text/javascript' }));
  try { await ctx.audioWorklet.addModule(url); return true; } catch (e) { console.warn('[audio] no worklets', e); return false; } finally { URL.revokeObjectURL(url); }
}
