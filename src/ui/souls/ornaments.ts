/** Engraved line work of the souls look. The vocabulary is Gothic tracery: barbed quatrefoils, lozenges, crockets, a rose window.
 *  Everything is built as vector paths, bars even at the exact pixel size, so hairlines stay crisp on every screen. */

const f = (n: number) => String(Math.round(n * 100) / 100);
const P = (x: number, y: number) => `${f(x)} ${f(y)}`;
const TAU = Math.PI * 2;

/** gradients shared by every svg of the hud, injected once */
export const DEFS = `<svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs>
<linearGradient id="g-gold" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#f1ddab"/><stop offset=".32" stop-color="#c9a767"/>
<stop offset=".62" stop-color="#8a6a38"/><stop offset="1" stop-color="#4d3a1f"/></linearGradient>
<linearGradient id="g-gold-d" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#9c8250"/><stop offset=".5" stop-color="#6b5430"/>
<stop offset="1" stop-color="#35281a"/></linearGradient>
<linearGradient id="g-dark" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#1d1813"/><stop offset="1" stop-color="#090807"/></linearGradient>
<radialGradient id="g-gem" cx=".38" cy=".3" r=".8"><stop offset="0" stop-color="#ff8a66"/><stop offset=".3" stop-color="#b3221a"/>
<stop offset=".75" stop-color="#4d0b08"/><stop offset="1" stop-color="#1c0403"/></radialGradient>
</defs></svg>`;

/** outline of a quatrefoil with thorns between the lobes (the "barbed quatrefoil" of Gothic panels).
 *  phi = half opening of each lobe's arc: smaller makes broader thorns */
export function barbed(cx: number, cy: number, lobe: number, off: number, barb: number, phi = 1.08): string {
  let d = '';
  for (let i = 0; i < 4; i++) {
    const t = i * TAU / 4, ox = cx + Math.cos(t) * off, oy = cy + Math.sin(t) * off;
    d += (i ? 'L' : 'M') + P(ox + Math.cos(t - phi) * lobe, oy + Math.sin(t - phi) * lobe) + `A${f(lobe)} ${f(lobe)} 0 0 1 `
      + P(ox + Math.cos(t + phi) * lobe, oy + Math.sin(t + phi) * lobe);
    d += 'L' + P(cx + Math.cos(t + TAU / 8) * barb, cy + Math.sin(t + TAU / 8) * barb);
  }
  return d + 'Z';
}
export function foil(cx: number, cy: number, n: number, lobe: number, off: number, rot = 0): string {
  // n lobes that touch: plain trefoil, quatrefoil, cinquefoil
  const half = Math.PI / n; const chord = off * Math.sin(half);
  const inner = off * Math.cos(half) - Math.sqrt(Math.max(0, lobe * lobe - chord * chord)); let d = '';
  for (let i = 0; i < n; i++) {
    const t = rot + i * TAU / n, a = t - half, b = t + half;
    d += (i ? '' : 'M' + P(cx + Math.cos(a) * inner, cy + Math.sin(a) * inner)) + `A${f(lobe)} ${f(lobe)} 0 1 1 `
      + P(cx + Math.cos(b) * inner, cy + Math.sin(b) * inner);
  }
  return d + 'Z';
}
export const lozenge = (x: number, y: number, rx: number, ry: number) => `M${P(x - rx, y)}L${P(x, y - ry)}L${P(x + rx, y)}L${P(x, y + ry)}Z`;
export const circle = (x: number, y: number, r: number) => `M${P(x - r, y)}A${f(r)} ${f(r)} 0 1 1 ${P(x + r, y)}A${f(r)} ${f(r)} 0 1 1 ${P(x - r, y)}Z`;

/** Right end of the boss bar, drawn for a bar 18 high, viewBox -30 -26 110 52, bar axis y = 0, the bar ends at x = 0. */
export const BOSS_CAP = (() => {
  const both = (d: (s: number) => string) => d(-1) + d(1);
  // a gable over the end of the bar: leaves the frame line, rises to a thorn, comes down behind the quatrefoil
  const gable = both(s => `M${P(-26, s * 10.6)}C${P(-14, s * 10.9)} ${P(-3.5, s * 11.6)} ${P(1.2, s * 23)}`
    + `C${P(2.6, s * 15.8)} ${P(5.6, s * 12.6)} ${P(9, s * 11)}L${P(6, s * 9.4)}C${P(-2, s * 9.6)} ${P(-14, s * 9.6)} ${P(-26, s * 10.6)}Z`);
  // crockets: leaves that curl away from the spear
  const leaf = both(s => `M${P(34, s * 1.6)}C${P(35.4, s * 6)} ${P(38.6, s * 9.8)} ${P(45.5, s * 13)}`
    + `C${P(42.6, s * 13.6)} ${P(39, s * 13)} ${P(36.4, s * 11)}C${P(33.4, s * 8.6)} ${P(31.8, s * 5)} ${P(31.6, s * 1.8)}Z`);
  const spear = `M${P(32, 0)}C${P(35, -4.2)} ${P(39.5, -4)} ${P(44, -2.2)}C${P(51, -.9)} ${P(60, -.4)} ${P(78, 0)}`
    + `C${P(60, .4)} ${P(51, .9)} ${P(44, 2.2)}C${P(39.5, 4)} ${P(35, 4.2)} ${P(32, 0)}Z`;
  const quat = barbed(17.5, 0, 6.6, 6.2, 17.2);
  return `<g fill="none" stroke-linejoin="round" stroke-linecap="round">
<path d="${gable}${quat}${leaf}${spear}" fill="#000" fill-opacity=".5" stroke="#000" stroke-opacity=".42" stroke-width="3"/>
<path d="${gable}" fill="url(#g-gold)"/>
<path d="${leaf}" fill="url(#g-gold)"/><path d="${spear}" fill="url(#g-gold)"/><path d="M35 0H62" stroke="#4a3518" stroke-width=".6"/>
<path d="${quat}" fill="url(#g-dark)" stroke="url(#g-gold)" stroke-width="1.15"/>
<path d="${foil(17.5, 0, 4, 4.3, 5)}" stroke="#7d6238" stroke-width=".65"/>
<path d="${lozenge(17.5, 0, 3.9, 4.9)}" fill="url(#g-gem)" stroke="url(#g-gold)" stroke-width=".8"/>
</g>`;
})();

/** The seal the player's bars hang from. viewBox -30 -30 60 60 */
export const SEAL = (() => {
  let ticks = '';
  for (let i = 0; i < 32; i++) {
    const a = i * TAU / 32, r0 = i % 4 ? 23.4 : 22.6, r1 = 24.8; ticks += `M${P(Math.cos(a) * r0, Math.sin(a) * r0)}L${P(Math.cos(a) * r1, Math.sin(a) * r1)}`;
  }
  return `<g fill="none" stroke-linejoin="round" stroke-linecap="round">
<circle r="27" fill="#0a0908" fill-opacity=".78"/>
<circle r="26" stroke="url(#g-gold)" stroke-width="1.3"/><circle r="21.4" stroke="url(#g-gold-d)" stroke-width=".7"/>
<path d="${ticks}" stroke="#8f7443" stroke-width=".7"/>
<path d="${barbed(0, 0, 8.6, 8.4, 21)}" stroke="url(#g-gold)" stroke-width=".95" fill="#120f0c"/>
</g>`;
})();

/** An upright sword, point down, 34 high around the origin */
export const SWORD = `<g fill="none" stroke-linejoin="round">
<path d="M-1.7 -6.5L-1.35 12.5L0 17L1.35 12.5L1.7 -6.5Z" fill="#cfe3ea" stroke="#5f7f8c" stroke-width=".5"/>
<path d="M0 -6.5V11" stroke="#7fb4c8" stroke-width=".7"/>
<path d="M-7 -8.3C-4 -7.2 -2 -7.4 0 -7.4C2 -7.4 4 -7.2 7 -8.3C6.4 -6.6 3 -5.6 0 -5.6C-3 -5.6 -6.4 -6.6 -7 -8.3Z" fill="url(#g-gold)"/>
<path d="M-.95 -7.6V-13.6H.95V-7.6Z" fill="#4a3522"/><circle cy="-15" r="1.7" fill="url(#g-gold)"/></g>`;

/** A hairline that fades out at both ends, with a small lozenge in the middle. z = its size in units of 1 % of the height. The lines are css boxes, so they
 *  snap to device pixels, and grow from the middle with --s (0..1) */
export const rule = (z = 1.1) => `<div class="rule" style="--z:${z}"><svg viewBox="-6 -6 12 12" aria-hidden="true">
<path d="${lozenge(0, 0, 5, 5)}" fill="#0b0907" stroke="#d8bd84" stroke-width="1"/><path d="${lozenge(0, 0, 1.9, 1.9)}" fill="#ecd7a4"/></svg></div>`;

/** Two lozenges, one in the other: the sign of a held lock and the knob of the volume. viewBox -12 -12 24 24 */
export const RETICLE = `<path d="${lozenge(0, 0, 8.5, 8.5)}" fill="none" stroke="#d8bd84" stroke-width="1"/>
<path d="${lozenge(0, 0, 2.6, 2.6)}" fill="#f4e6c2"/>`;
export const KNOB = `<path d="${lozenge(0, 0, 9, 9)}" fill="#14110d" stroke="url(#g-gold)" stroke-width="1.6"/>
<path d="${lozenge(0, 0, 3.4, 3.4)}" fill="#f0dcae"/>`;

/** Frame of a bar at exact size. w,h = inner size in px, px = one device pixel in css px, root = side the bar hangs from. */
export function barFrame(w: number, h: number, px: number, root: 'left' | 'right' | 'both'): string {
  const g = Math.max(px, Math.round(h * 0.17 / px) * px), t = Math.max(px, Math.round(h * 0.085 / px) * px), pad = Math.ceil(h * 2.2);
  const y0 = pad - g - t / 2, y1 = pad + h + g + t / 2, mid = pad + h / 2, W = w + pad * 2, H = h + pad * 2; const id = `b${Math.round(w)}${root[0]}`;
  const tip = (x: number, s: number) => {   // the two lines meet in a small lozenge
    const L = h * 1.15, q = h * .3;
    return `M${P(x, y0)}C${P(x + s * L * .5, y0)} ${P(x + s * L * .62, mid)} ${P(x + s * L, mid)}`
      + `C${P(x + s * L * .62, mid)} ${P(x + s * L * .5, y1)} ${P(x, y1)}`
      + `M${P(x + s * (L + q * .2), mid)}L${P(x + s * (L + q * 1.4), mid - q)}L${P(x + s * (L + q * 3.4), mid)}L${P(x + s * (L + q * 1.4), mid + q)}Z`;
  };
  const x0 = pad - g, x1 = pad + w + g; let d = `M${P(x0, y0)}H${f(x1)}M${P(x0, y1)}H${f(x1)}`;
  if (root === 'right') d += tip(x0, -1); else if (root === 'left') d += tip(x1, 1);
  return `<svg class="frame" width="${f(W)}" height="${f(H)}" viewBox="0 0 ${f(W)} ${f(H)}" style="left:${f(-pad)}px;top:${f(-pad)}px" aria-hidden="true">
<defs><linearGradient id="${id}" gradientUnits="userSpaceOnUse" x1="${f(x0 - h * 2)}" x2="${f(x1 + h * 2)}" y1="0" y2="0">
<stop offset="0" stop-color="#e8cf9a"/><stop offset=".07" stop-color="#b2925a"/><stop offset=".19" stop-color="#806640" stop-opacity=".72"/>
<stop offset=".31" stop-color="#c3a368"/><stop offset=".44" stop-color="#8a6d42" stop-opacity=".8"/><stop offset=".58" stop-color="#ceb078"/>
<stop offset=".72" stop-color="#7d6239" stop-opacity=".74"/><stop offset=".86" stop-color="#b99a60"/><stop offset="1" stop-color="#ecd5a3"/></linearGradient></defs>
<path d="${d}" fill="none" stroke="#000" stroke-opacity=".55" stroke-width="${f(t + 2 * px)}"/>
<path d="${d}" fill="none" stroke="url(#${id})" stroke-width="${f(t)}"/></svg>`;
}

/** Gothic rose window, the emblem of the loading screen: n lights, each a <g class="petal"> that can be lit. viewBox -100 -100 200 200 */
export function roseWindow(n = 12): string {
  const petals: string[] = [], trac: string[] = []; const half = Math.PI / n; let lead = '';
  const pt = (r: number, a: number) => P(Math.sin(a) * r, -Math.cos(a) * r);
  for (let i = 0; i < n; i++) {
    const a = i * TAU / n; const r0 = 27, r1 = 66, w0 = half * .74, w1 = half * .82;
    // a lancet light: narrow foot, straight sides, pointed-round head with a foil above
    const d = `M${pt(r0, a - w0)}L${pt(r1, a - w1)}A17 17 0 0 1 ${pt(r1 + 14.5, a)}A17 17 0 0 1 ${pt(r1, a + w1)}`
      + `L${pt(r0, a + w0)}A${r0} ${r0} 0 0 0 ${pt(r0, a - w0)}Z`;
    petals.push(`<path class="petal" d="${d}"/>`);
    // lead between the panes: two arrows and a cross in the head
    for (const [r, k] of [[41, .76], [56, .79]] as const) lead += `M${pt(r, a - half * k)}L${pt(r + 6, a)}L${pt(r, a + half * k)}`;
    lead += `M${pt(47, a)}L${pt(56, a)}M${pt(62, a)}L${pt(80, a)}M${pt(70, a - half * .8)}L${pt(70, a + half * .8)}`;
    const b = a + half, cx = Math.sin(b) * 83.4, cy = -Math.cos(b) * 83.4; trac.push(foil(cx, cy, 3, 2.7, 3.1, b - Math.PI / 2));
  }
  let ring = ''; for (let i = 0; i < n * 5; i++) { const a = i * TAU / (n * 5); ring += `M${pt(i % 5 ? 95.2 : 94, a)}L${pt(97, a)}`; }
  return `<g fill="none" stroke-linejoin="round" stroke-linecap="round"><g class="lights">${petals.join('')}</g><path class="lead" d="${lead}"/>
<path class="trac" d="${trac.join('')}"/>
<circle class="r1" r="98.5"/><circle class="r2" r="92.4"/><path class="ticks" d="${ring}"/><circle class="r2" r="22.5"/>
<path class="hub" d="${foil(0, 0, 6, 5, 9.2, Math.PI / 2)}"/><circle class="r2" r="3.4"/></g>`;
}
