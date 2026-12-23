/** The potion. Three renders of the same flask (empty, full, highlights only, made by src/ui/art/flask.py) are put together on a small
 *  canvas: the full one shows below the surface of the liquid, which sinks when a potion is drunk and sloshes when the knight moves it. */
import { Box, clamp01, h, move, scale } from '../anim';
import type { HudState } from '../state';
import META from './flask.json';

const BASE = import.meta.env.BASE_URL + 'assets/ui/';
const load = (n: string) => { const i = new Image(); i.decoding = 'async'; i.src = BASE + n; return i; };

export class Flask {
  readonly el = h('div.flask'); private cv = document.createElement('canvas'); private c = this.cv.getContext('2d')!;
  private glow = new Box(h('div.fglow')); private hold = new Box(h('div.fhold'));
  private img = { empty: load('flask-empty.webp'), full: load('flask-full.webp'), spec: load('flask-spec.webp') };
  private level = -1; private tilt = 0; private vel = 0; private drawn = ''; private grey = 0; private last = 0; private hurt = false; private H = 0;
  /** all three pictures are decoded */
  readonly ready = Promise.all(Object.values(this.img).map(i => i.decode().catch(() => {}))).then(() => { this.drawn = ''; });
  constructor() {
    this.hold.el.append(this.cv); this.el.append(this.glow.el, this.hold.el); for (const i of Object.values(this.img)) i.onload = () => { this.drawn = ''; };
  }

  layout(u: number, dpr: number): void {
    const H = this.H = Math.round(u * 12.5 * dpr), W = Math.round(H * META.width / META.height); this.cv.width = W; this.cv.height = H;
    this.cv.style.width = W / dpr + 'px'; this.cv.style.height = H / dpr + 'px'; this.drawn = '';
  }

  update(s: HudState, u: number): void {
    const dt = Math.min(0.05, Math.max(0, s.time - this.last)); this.last = s.time; const target = s.potions / Math.max(1, s.maxPotions);
    if (this.level < 0 || s.fightT < 0.1) this.level = target;
    else this.level += Math.sign(target - this.level) * Math.min(Math.abs(target - this.level), dt * 0.42);
    // slosh: a damped pendulum, kicked by blows and by drinking
    if (s.hurtT < 0.05 && !this.hurt) this.vel += 5 * (0.5 + s.hurt * 4); this.hurt = s.hurtT < 0.05; if (s.healT < 0.05) this.vel -= 0.9;
    this.vel += (-this.tilt * 70 - this.vel * 3.1) * dt; this.tilt += this.vel * dt;
    if (Math.abs(this.tilt) + Math.abs(this.vel) < 0.004) this.tilt = this.vel = 0;
    this.grey += clamp01(s.potions ? 0 : 1) > this.grey ? dt * 2 : -dt * 4; this.grey = clamp01(this.grey);
    // drinking: the flask is lifted and tipped, then comes back
    const d = s.drinkT, up = d < 1.5 && s.drinkT <= s.healT + 1.6 ? Math.min(1, d / 0.22) * (1 - clamp01((d - 0.9) / 0.5)) : 0, k = up * up * (3 - 2 * up);
    this.hold.transform(k > 0.002 ? `${move(k * u * 0.5, -k * u * 1.1)} rotate(${(k * 15).toFixed(2)}deg)` : '');
    const hl = s.healT < 1.1 ? 1 - s.healT / 1.1 : 0;
    this.glow.opacity(s.potions || hl > 0 ? Math.round((0.34 + 0.05 * Math.sin(s.time * 1.7)) * 80) / 80 + 0.6 * hl * hl : 0);
    this.glow.transform(hl > 0 ? scale(1 + 0.4 * hl) : '');
    const key = `${(this.level * this.H).toFixed(0)}|${(this.tilt * 60).toFixed(0)}|${(this.grey * 12).toFixed(0)}`;
    if (key !== this.drawn) { this.drawn = key; this.draw(); }
  }

  private draw(): void {
    const { c, cv, img } = this, W = cv.width, H = cv.height;
    if (!img.empty.complete || !img.full.complete || !img.empty.naturalWidth || !img.full.naturalWidth) { this.drawn = ''; return; }
    c.setTransform(1, 0, 0, 1, 0, 0); c.clearRect(0, 0, W, H); c.imageSmoothingQuality = 'high'; c.drawImage(img.empty, 0, 0, W, H);
    if (this.level > 0.004) {
      const P = META.profile, n = P.length - 1, t = META.bottom + (META.top - META.bottom) * this.level, i = clamp01(t) * n, a = P[Math.floor(i)],
        b = P[Math.min(n, Math.floor(i) + 1)], q = i % 1, r = (a[1] + (b[1] - a[1]) * q) * H, y = (a[0] + (b[0] - a[0]) * q) * H, x = META.axis * W,
        e = META.squash;
      const m = Math.tan(Math.max(-0.5, Math.min(0.5, this.tilt * 0.55)));
      c.save(); c.beginPath(); c.moveTo(0, H); c.lineTo(0, y - (0 - x) * -m); c.lineTo(x - r, y + -r * m);
      c.ellipse(x, y, r, r * e, Math.atan(m), Math.PI, 0, true); c.lineTo(W, y + (W - x) * m); c.lineTo(W, H); c.closePath(); c.clip();
      c.drawImage(img.full, 0, 0, W, H); c.restore();
      const g = c.createRadialGradient(x, y + r * e * 0.4, r * 0.05, x, y, r); g.addColorStop(0, 'rgba(255,190,92,.95)');
      g.addColorStop(0.55, 'rgba(238,110,34,.88)'); g.addColorStop(1, 'rgba(150,34,12,.85)'); c.save(); c.translate(x, y); c.rotate(Math.atan(m));
      c.scale(1, e); c.beginPath(); c.arc(0, 0, r * 0.985, 0, 7); c.restore(); c.fillStyle = g; c.fill();
      c.lineWidth = Math.max(1, H * 0.006); c.strokeStyle = 'rgba(255,214,140,.55)'; c.stroke();
      if (img.spec.complete && img.spec.naturalWidth) {
        c.globalCompositeOperation = 'lighter'; c.drawImage(img.spec, 0, 0, W, H); c.globalCompositeOperation = 'source-over';
      }
    }
    if (this.grey > 0) {
      c.globalCompositeOperation = 'saturation'; c.fillStyle = `rgba(110,110,110,${(this.grey * 0.85).toFixed(3)})`; c.fillRect(0, 0, W, H);
      c.globalCompositeOperation = 'destination-in'; c.globalAlpha = 1; c.drawImage(img.empty, 0, 0, W, H);
      c.globalCompositeOperation = 'source-over';
    }
  }
}
