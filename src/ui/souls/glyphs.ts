/** Hairline glyphs of keys, mouse and pad for the souls look. Height 1.5em, drawn in currentColor, the active part in --lit. */
import type { Part } from '../controls';

const svg = (w: number, body: string) =>
  `<svg class="gl" viewBox="0 0 ${w} 24" style="width:${(w / 16).toFixed(3)}em" aria-hidden="true">${body}</svg>`;
const S = 'fill="none" stroke="currentColor" stroke-width="1.25" stroke-linejoin="round" stroke-linecap="round"';
const LIT = 'fill="var(--lit)" stroke="none"';

function mouse(which: string): string {
  const x = which === 'move' ? 9 : 3; const w = which === 'move' ? 30 : 18;
  const L = `<path d="M${x + .9} 9.6V8.4A5.1 5.1 0 0 1 ${x + 5.3} 3.4V9.6Z" ${LIT}/>`,
    R = `<path d="M${x + 11.1} 9.6V8.4A5.1 5.1 0 0 0 ${x + 6.7} 3.4V9.6Z" ${LIT}/>`;
  const lit = which === 'left' ? L : which === 'right' ? R : which === 'both' ? L + R : '';
  const wheel = which === 'middle' ? `<rect x="${x + 4.4}" y="4.6" width="3.2" height="6.4" rx="1.6" ${LIT}/>` : `<path d="M${x + 6} 5.6V8" ${S}/>`;
  const arrows = which === 'move' ? `<path d="M5.6 9.4L3 12L5.6 14.6M24.4 9.4L27 12L24.4 14.6" ${S}/>` : '';
  return svg(w,
    `${lit}<rect x="${x}" y="2.6" width="12" height="18.8" rx="6" ${S}/><path d="M${x} 10.4H${x + 12}" ${S} stroke-opacity=".6"/>${wheel}${arrows}`);
}
const key = (t: string) => `<span class="key${t.length > 1 ? ' wide' : ''}">${t}</span>`;
function stick(which: string): string {
  const press = which.endsWith('c'), letter = which[0].toUpperCase();
  return svg(24, `<circle cx="12" cy="12" r="9.7" ${S} class="edge"/>`
    + `<circle cx="12" cy="12" r="6.3" ${press ? 'fill="var(--lit)"' : `${S} class="edge"`}/>`
    + `<text x="12" y="15.3" class="gt" fill="${press ? '#0c0b0a' : 'currentColor'}">${letter}</text>`
    + (press ? '' : `<path d="M12 .6V2M12 22V23.4M.6 12H2M22 12H23.4" ${S}/>`));
}
function pad(which: string): string {
  if (which === 'Start' || which === 'Select') return `<span class="key wide pill">${which}</span>`;
  // bumpers are flat, triggers tall. The outer upper corner is round, the inner one is cut short, like on the pad
  const left = which[0] === 'L', trig = which[1] === '2', w = trig ? 25 : 29, top = trig ? 1.6 : 4.4, foot = trig ? 21.6 : 19.8, r = trig ? 9 : 7.6;
  const x1 = w - 1.2, d = `M1.2 ${foot - 2.4}V${top + r}C1.2 ${top + r * 0.4} ${1.2 + r * 0.4} ${top} ${1.2 + r} ${top}`
    + `H${x1 - 2.2}C${x1 - 0.8} ${top} ${x1} ${top + 0.8} ${x1} ${top + 2.2}V${foot - 2.4}`
    + `C${x1} ${foot - 0.8} ${x1 - 0.8} ${foot} ${x1 - 2.4} ${foot}H3.6C2 ${foot} 1.2 ${foot - 0.8} 1.2 ${foot - 2.4}Z`;
  return svg(w, `<path d="${d}" ${S} class="edge" ${left ? '' : `transform="translate(${w} 0) scale(-1 1)"`}/>`
    + `<text x="${w / 2 + (left ? 0.5 : -0.5)}" y="${(top + foot) / 2 + 4.4}" class="gt big">${which}</text>`);
}
/** the arms that count are lit: 'up', 'ud' = up and down, 'lr' = left and right */
const ARMS: Record<string, string> = { up: 'M12 3.6L14 7.4H10Z', ud: 'M12 3.6L14 7.4H10ZM12 20.4L14 16.6H10Z', lr: 'M3.6 12L7.4 10V14ZM20.4 12L16.6 10V14Z' };
const dpad = (which: string) => svg(24, `<path d="M9 9V3.4C9 2.5 9.6 2 10.4 2H13.6C14.4 2 15 2.5 15 3.4V9H20.6C21.5 9 22 9.6 22 10.4V13.6`
  + `C22 14.4 21.5 15 20.6 15H15V20.6C15 21.5 14.4 22 13.6 22H10.4C9.6 22 9 21.5 9 20.6V15H3.4C2.5 15 2 14.4 2 13.6V10.4`
  + `C2 9.6 2.5 9 3.4 9Z" ${S}/><path d="${ARMS[which]}" ${LIT}/>`);
/** The four buttons under the right thumb, the lit one is meant. Their letters differ from pad to pad, their places do not */
const face = (which: string) => svg(26, `<g ${S}>${[[13, 4.7, ''], [5.7, 12, ''], [20.3, 12, 'b'], [13, 19.3, 'a']].map(([x, y, n]) =>
  `<circle cx="${x}" cy="${y}" r="3.1"${n === which || (which === 'any' && n === 'a') ? ' style="fill:var(--lit);stroke:var(--lit)"' : ''}/>`).join('')}</g>`);
/** the button with the cross */
const cross = () => svg(24, `<circle cx="12" cy="12" r="9.7" ${S} class="edge"/><path d="M8.3 8.3L15.7 15.7M15.7 8.3L8.3 15.7" ${S} style="stroke:var(--lit)"/>`);
const arrows = (which: string) => (which === 'ud' ? ['M12 15.6V8.4M8.8 11.4L12 8.2L15.2 11.4', 'M12 8.4V15.6M8.8 12.6L12 15.8L15.2 12.6'] : ['M15.6 12H8.4M11.4 8.8L8.2 12L11.4 15.2', 'M8.4 12H15.6M12.6 8.8L15.8 12L12.6 15.2'])
  .map(d => `<span class="key">${svg(24, `<path d="${d}" ${S} style="stroke:var(--lit)"/>`)}</span>`).join('');
/** a key and a mouse button: whatever lies nearest */
const any = () => svg(40, `<rect x="2" y="6.6" width="14.4" height="13.4" rx="2.6" ${S}/><path d="M5.8 16.6H12.6" ${S} stroke-opacity=".6"/>`
  + `<g transform="translate(20 0)"><path d="M3.9 9.6V8.4A5.1 5.1 0 0 1 8.3 3.4V9.6Z" ${LIT}/>`
  + `<rect x="3" y="2.6" width="12" height="18.8" rx="6" ${S}/><path d="M3 10.4H15M9 5.6V8" ${S} stroke-opacity=".7"/></g>`);
const DRAW: Record<string, (which: string) => string> = { key, mouse, stick, pad, dpad, face, cross, arrows, any };

/** html of one part of a binding */
export function partHtml(p: Part): string {
  if (p[0] !== '@') return p === '+' ? '<i class="plus">+</i>' : `<span class="tx">${p.replace('&', '&amp;')}</span>`;
  const [kind, v] = p.slice(1).split(':'); return DRAW[kind](v);
}
export const bindingHtml = (parts: readonly Part[]) => parts.map(partHtml).join('');
