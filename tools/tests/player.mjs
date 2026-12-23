// The knight: walking in both camera modes, commitment, chains, buffer, how a swing carries him to his target, stamina, shield, potions, walls.
import { start } from './lib.mjs';
const s = await start('player');
const C = await s.run(() => ({ P: G.CFG.player, meta: Object.fromEntries(['light_1', 'light_2', 'light_3', 'heavy_1', 'heavy_2', 'parry', 'drink', 'hit_light'].map(c => [c, G.g.player.character.animator.meta(c)])) }));
const at = (clip, n) => C.meta[clip].events.find(e => e.n === n)?.t;

s.section('orbit mode: the stick is relative to the camera');
{
  const r = await s.run(() => { const out = []; for (const cam of [0, 70, 160, -110]) for (const [name, mv, off] of [['W', [0, 1], 0], ['S', [0, -1], 180], ['A', [-1, 0], 90], ['D', [1, 0], -90]]) {
    T.fresh({ player: [0, 0, 0], boss: [0, 11, 180], hold: true }); G.view(cam); G.input({ move: mv }); const y0 = G.state().cam.yaw; G.sim(30); const a = G.state(); G.sim(20); const b = G.state();
    const dir = Math.atan2(b.player.x - a.player.x, b.player.z - a.player.z), want = (cam + off) * T.deg; out.push({ name, cam, err: Math.abs(T.wrap(dir - want)) / T.deg, face: Math.abs(T.wrap(b.player.yaw - want)) / T.deg, speed: b.player.speed, turned: Math.abs(T.wrap(b.cam.yaw - y0)) / T.deg }); }
    return out; });
  s.ok('runs where the stick points, 4 keys x 4 camera angles', r.every(x => x.err < 1.5), `worst ${Math.max(...r.map(x => x.err)).toFixed(2)} deg`);
  s.ok('faces where he runs', r.every(x => x.face < 1.5), `worst ${Math.max(...r.map(x => x.face)).toFixed(2)} deg`);
  s.ok('at run speed', r.every(x => Math.abs(x.speed - C.P.runSpeed) < .05), r[0].speed.toFixed(2));
  s.ok('the camera does not turn by itself', r.every(x => x.turned < .001));
}
s.section('target mode: he faces the target and walks, strafes, backs off');
{
  const r = await s.run(() => { const one = mv => { T.fresh({ player: [0, -1, 0], boss: [0, 4, 180], hold: true }); G.press('lock'); G.sim(40); G.input({ move: mv }); G.sim(20); const a = G.state(); G.sim(40); const b = G.state();
    const to = Math.atan2(b.boss.x - b.player.x, b.boss.z - b.player.z); return { mode: b.cam.mode, dd: b.dist - a.dist, speed: b.player.speed, face: Math.abs(T.wrap(b.player.yaw - to)) / T.deg, moved: Math.hypot(b.player.x - a.player.x, b.player.z - a.player.z), side: (b.player.x - a.player.x) }; };
    return { w: one([0, 1]), s: one([0, -1]), a: one([-1, 0]), d: one([1, 0]), wd: one([1, 1]) }; });
  s.ok('locked', Object.values(r).every(x => x.mode === 'target'));
  s.ok('always faces Oswald', Object.values(r).every(x => x.face < 3), `worst ${Math.max(...Object.values(r).map(x => x.face)).toFixed(2)} deg`);
  s.near('W walks towards him', r.w.speed, C.P.lockForward, .05); s.ok('... and the distance shrinks', r.w.dd < -1.5, r.w.dd.toFixed(2));
  s.near('S backs off', r.s.speed, C.P.lockBack, .05); s.ok('... and the distance grows', r.s.dd > 1.2, r.s.dd.toFixed(2));
  s.near('A strafes', r.a.speed, C.P.lockStrafe, .05); s.ok('... on a circle round him', Math.abs(r.a.dd) < .12 && r.a.side > 1, `distance changed by ${r.a.dd.toFixed(3)}, x ${r.a.side.toFixed(2)}`);
  s.ok('D strafes the other way', Math.abs(r.d.dd) < .12 && r.d.side < -1, r.d.side.toFixed(2));
}
s.section('an attack is a commitment');
{
  const r = await s.run(() => { const out = {}; const A = () => G.state().player;
    // everything the player could try before the attack is finishing
    for (const [name, act] of [['walk', () => G.input({ move: [0, -1] })], ['shield', () => G.input({ block: true })], ['parry', () => G.press('parry')], ['potion', () => G.press('potion')]]) {
      T.fresh({ hold: true }); G.press('heavy'); G.sim(6); let bad = 0, first = null; const m = G.g.player.character.animator.meta('heavy_1'), cancel = m.events.find(e => e.n === 'cancel').t;
      for (let i = 0; i < 300; i++) { act(); const p = G.sim(1).player; if (p.state !== 'attack') { first = i / 60 + .1; if (first < cancel - .02) bad++; break; } } out[name] = { left: first, cancel, bad };
    }
    return out; });
  for (const [k, v] of Object.entries(r)) s.ok(`${k} cannot break a heavy attack before 'cancel', works right after`, v.bad === 0 && v.left !== null && v.left - v.cancel < .09, `left at ${v.left?.toFixed(3)} s, cancel at ${v.cancel}`);
}
s.section('chains and the input buffer');
{
  const r = await s.run(() => { T.fresh({ hold: true }); const seen = []; let last = ''; G.press('light'); for (let i = 0; i < 400 && seen.length < 5; i++) { const p = G.sim(1).player; if (p.clip && p.clip !== last) { seen.push([p.clip, +(p.t).toFixed(3)]); last = p.clip; } if (p.state === 'attack' && !p.buffered && i % 5 === 0) { G.set({ stamina: 100 }); G.press('light'); } } return seen; });
  s.ok('light 1 > 2 > 3 > 1', r.map(x => x[0]).slice(0, 4).join() === 'light_1,light_2,light_3,light_1', r.map(x => x[0]).join(' '));
  const c = await s.run(() => { T.fresh({ hold: true }); G.press('light'); G.sim(3); const m = G.g.player.character.animator.meta('light_1'), open = m.events.find(e => e.n === 'chain_open').t; let started = null; G.sim(Math.max(1, Math.round(open * 60) - 10)); G.press('light'); const pre = G.state().player.t; for (let i = 0; i < 60; i++) { const p = G.sim(1).player; if (p.clip === 'light_2') { started = i; break; } } const o = { open, pre, startedAt: pre + (started + 1) / 60 }; return o; });
  s.ok('a follow-up pressed early starts exactly at chain_open', c.startedAt - c.open >= -.001 && c.startedAt - c.open < .04, `pressed ${c.pre.toFixed(3)}, open ${c.open}, started ${c.startedAt.toFixed(3)}`);
  // two presses, so many seconds apart: whatever he is doing, the second one waits until he can do it. Only the same thing twice in a row, parry or potion, goes stale
  const b = await s.run(() => { const go = (one, two, gap) => { T.fresh({ hold: true }); G.set({ hp: 400 }); G.press(one); let k = 1; for (let i = 0; i < 300; i++) { if (k === 1 && i / 60 >= gap - 1e-6) { G.press(two); k = 2; } G.sim(1); } return G.log.filter(e => /player:(attack|parry)/.test(e.k) || (e.k === 'player:drink' && e.phase === 'start')).length; };
    const all = ['light', 'heavy', 'parry', 'potion'], out = {}; for (const one of all) for (const two of all) { if (one === two && (one === 'parry' || one === 'potion')) continue; out[`${one} > ${two}`] = [.13, .2, .3, .5, .7].map(gap => go(one, two, gap)); } return { out, twice: ['parry', 'potion'].map(a => go(a, a, .1)) }; });
  const lost = Object.entries(b.out).filter(([, v]) => v.some(n => n !== 2)).map(([k, v]) => `${k}: ${v.join(' ')}`); s.ok('no press is lost while he is busy', lost.length === 0, lost.join('; ') || `${Object.keys(b.out).length} pairs, .13 to .7 s apart`); s.ok('but a nervous double press gives one parry and one potion', b.twice.join() === '1,1', b.twice.join(' '));
}
s.section('which swing follows, and the heavy one that was meant');
{
  const r = await s.run(() => { const P = G.g.player, go = (...list) => { T.fresh({ hold: true }); let k = 0; for (let i = 0; i < 600; i++) { if (k < list.length && !P.combat.buffered && (P.state !== 'attack' ? !k : P.combat.chainOpen)) { G.set({ stamina: 100 }); G.press(list[k++]); } G.sim(1); } return T.log('player:attack').map(e => `${e.kind[0]}${e.combo + 1}`).join(' '); };
    // shift comes some pictures after the button
    const late = (n, times = 1, full = 100) => { T.fresh({ hold: true }); G.set({ stamina: full }); G.press('light'); G.sim(n); for (let i = 0; i < times; i++) G.press('heavy'); G.sim(2); const p = G.state().player, first = { clip: p.clip, t: p.t, spent: full - p.stamina }; G.sim(20); G.press('heavy'); G.sim(80); return { ...first, chain: T.log('player:attack').map(e => `${e.kind[0]}${e.combo + 1}`).join(' '), whoosh: T.log('player:whoosh').length }; };
    return { pairs: { 'l l l l': go('light', 'light', 'light', 'light'), 'h h h': go('heavy', 'heavy', 'heavy'), 'l h l h': go('light', 'heavy', 'light', 'heavy'), 'l l h l': go('light', 'light', 'heavy', 'light'), 'l l l h': go('light', 'light', 'light', 'heavy'), 'h h l': go('heavy', 'heavy', 'light') }, late: [1, 3, 6, 9].map(n => late(n)), twice: late(3, 2, 70) }; });
  const want = { 'l l l l': 'l1 l2 l3 l1', 'h h h': 'h1 h2 h1', 'l h l h': 'l1 h2 l3 h1', 'l l h l': 'l1 l2 h1 l2', 'l l l h': 'l1 l2 l3 h1', 'h h l': 'h1 h2 l3' };   // each begins where the blade was left: low left > back cut, high right > chop or first heavy
  const bad = Object.keys(want).filter(k => r.pairs[k] !== want[k]); s.ok('every swing begins where the last one left the blade', bad.length === 0, bad.map(k => `${k}: ${r.pairs[k]}`).join('; ') || Object.values(r.pairs).join(', '));
  const [a, b, c, d] = r.late, one = x => x.clip === 'heavy_1' && Math.abs(x.spent - C.P.heavy.stamina) < 2 && x.chain === 'l1 h1 h2' && x.whoosh === 2; s.ok('a heavy press within a tenth of a second replaces the light swing: paid once, first of its row, nothing is heard of the other, however often it is pressed', one(a) && one(b) && one(c) && one(r.twice), [a, b, c, r.twice].map(x => `${x.clip}, ${x.spent.toFixed(1)} spent, ${x.chain}`).join('; ')); s.ok('later it is the next swing', d.clip === 'light_1' && d.chain.startsWith('l1 h2'), `${d.clip}, ${d.chain}`);
}
s.section('a swing carries him to its target');
{
  const r = await s.run(() => { const P = G.g.player, B = G.g.boss, o = {}; const at = (kind, d, lock = true) => { T.fresh({ hold: true, player: [0, 0, 0], boss: [0, d, 180] }); if (lock) { G.press('lock'); G.sim(40); G.teleport({ player: [0, 0, 0], boss: [0, d, 180] }); } G.sim(1); G.clearLog(); G.press(kind); let hit = null, near = 9, v = 0, dv = 0, last = 0, live = 0; const on = P.shapes[`${kind}_1`].strikes[0].on; for (let i = 0; i < 70; i++) { const z = P.pos.z, stop = G.g.loop.frozen; G.sim(1); const q = G.state(), w = (P.pos.z - z) * 60; if (!stop && !G.g.loop.frozen) { v = Math.max(v, w); dv = Math.max(dv, Math.abs(w - last)); last = w; } near = Math.min(near, q.dist); if (q.player.t > on + .02 && !G.hits().length && q.player.state === 'attack') live = Math.max(live, w); if (hit === null && G.hits().length) hit = q.dist; } return { d, hit, near, v, dv }; };
    o.light = [1.4, 1.8, 2.2, 2.5].map(d => at('light', d)); o.heavy = [1.4, 2, 2.6, 3.1].map(d => at('heavy', d)); o.far = [at('light', 3.4), at('heavy', 4)]; o.free = at('light', 2.4, false);
    // turned away from him nothing pulls him round
    T.fresh({ hold: true, player: [0, 0, 180], boss: [0, 2.4, 180] }); G.view(180); G.sim(1); G.press('light'); G.sim(40); o.away = { z: P.pos.z, hits: G.hits().length };
    // out of the run
    const run = (kind, from, lock = false, next = null, regrip = false) => { T.fresh({ hold: true, player: [0, -8, 0], boss: [0, 1, 180] }); if (lock) { G.press('lock'); G.sim(40); G.teleport({ player: [0, -8, 0], boss: [0, 1, 180] }); } G.input({ move: [0, 1] }); let z0 = null, way = null, least = 9, then = next, c = 9; const clips = []; for (let i = 0; i < 400; i++) { const q = G.state(); if (z0 === null && q.dist < from) { z0 = q.player.z; G.press(kind); G.input(null); } if (then && P.combat.chainOpen) { G.set({ stamina: 100 }); G.press(then); then = null; } if (z0 !== null && regrip && G.state().player.t > .08) { regrip = false; G.press('heavy'); } G.sim(1); const p = G.state().player; if (z0 !== null && p.clip && clips.at(-1) !== p.clip) { clips.push(p.clip); if (clips.length === 1) c = P.shapes[p.clip].strikes[0].contact; } if (z0 !== null && p.state === 'attack' && p.t < c && p.t > .05 && way === null) least = Math.min(least, (p.z - q.player.z) * 60); if (z0 !== null && way === null && p.t >= c) way = p.z - z0; } return { from, way, hits: G.hits().length, near: G.state().dist, least, clips: clips.join(' ') }; };
    o.run = [run('light', 3.3), run('heavy', 4), run('light', 2.9, true)]; o.open = run('light', 7); o.near = run('light', 2); o.then = [run('light', 3.3, false, 'light'), run('light', 3.3, false, 'heavy')]; o.regrip = run('light', 5, false, null, true); o.leap = P.character.animator.has('run_attack');
    // metres the foot that stands best slides over the floor until a heavy blow out of the run lands, pressed at different moments of the stride
    const feet = ['ball_l', 'ball_r'].map(bone => ({ bone, was: P.pos.clone(), is: P.pos.clone() })), glide = from => { T.fresh({ hold: true, player: [0, -9, 0], boss: [0, 5, 180] }); G.input({ move: [0, 1] }); let on = false, sum = 0; for (let i = 0; i < 300; i++) { if (!on && P.pos.z > from) { on = true; G.press('heavy'); G.input(null); } for (const x of feet) P.character.worldPos(x.bone, x.was); G.sim(1); if (!on) continue; if (P.state !== 'attack' || P.combat.t >= P.shapes.heavy_1.strikes[0].contact) break; for (const x of feet) P.character.worldPos(x.bone, x.is); const m = feet.filter(x => x.was.y < .06 && x.is.y < .06).map(x => Math.hypot(x.is.x - x.was.x, x.is.z - x.was.z)); if (m.length) sum += Math.min(...m); } return sum; };
    o.glide = [-6, -5.7, -5.4, -5.1, -4.8, -4.5].map(glide); return o; });
  const hits = l => l.every(x => x.hit !== null); s.ok('a light swing finds him from 2.5 m, a heavy one from 3.1 m', hits(r.light) && hits(r.heavy) && r.free.hit !== null, `${[...r.light, ...r.heavy].filter(x => x.hit === null).map(x => x.d).join(' ') || 'also without the lock'}`); s.ok('there is an end to it', r.far.every(x => x.hit === null), 'nothing from 3.4 and 4 m');
  s.ok('never closer than the two bodies allow', [...r.light, ...r.heavy, r.free].every(x => x.near > C.P.radius + .95 - .01), `${Math.min(...[...r.light, ...r.heavy].map(x => x.near)).toFixed(2)} m`); s.ok('without a jump', [...r.light, ...r.heavy].every(x => x.v < 6.5 && x.dv < 2.2), `at most ${Math.max(...[...r.light, ...r.heavy].map(x => x.v)).toFixed(1)} m/s, from one picture to the next ${Math.max(...[...r.light, ...r.heavy].map(x => x.dv)).toFixed(1)}`); s.ok('and only towards somebody he aims at', r.away.hits === 0 && r.away.z < .1, `${r.away.z.toFixed(2)} m`);
  s.ok('out of the run he keeps his way and strikes in passing', r.run.every(x => x.hits === 1) && r.open.way > 1, r.run.map(x => `pressed at ${x.from} m: ${x.way?.toFixed(2)} m on, ${x.hits} hit`).join('; ') + `, in the open ${r.open.way?.toFixed(2)} m`); s.ok('he does not stand still on the way', r.open.least > 1, `never slower than ${r.open.least.toFixed(1)} m/s before the contact`);
  const slid = r.glide.reduce((a, b) => a + b) / r.glide.length; s.ok('his legs run on under the heavy sword, he does not glide', slid < .35, `a standing foot slides ${slid.toFixed(2)} m on average (${r.glide.map(x => x.toFixed(2)).join(' ')})`);
  // the leap is a clip of its own, the rules go on without it as well
  const leap = r.leap ? 'run_attack' : 'light_1'; s.ok(`a light swing out of the full run is ${r.leap ? 'the leap' : 'the first one (no clip run_attack)'}, near him and in target mode an ordinary one`, r.run[0].clips === leap && r.open.clips === leap && r.near.clips === 'light_1' && r.run[2].clips === 'light_1' && r.run[1].clips === 'heavy_1', [r.run[0], r.open, r.near, r.run[2]].map(x => x.clips).join(', '));
  s.ok('it goes on like the first light one, and a heavy press replaces it as well', r.then[0].clips === `${leap} light_2` && r.then[1].clips === `${leap} heavy_2` && r.regrip.clips === `${leap} heavy_1`, [...r.then, r.regrip].map(x => x.clips).join('; '));
}
s.section('stamina');
{
  const r = await s.run(() => { const cost = c => { T.fresh({ hold: true }); G.press(c); const a = G.sim(1).player.stamina; return a; };
    const o = { light: cost('light'), heavy: cost('heavy'), parry: cost('parry') };
    T.fresh({ hold: true }); G.set({ stamina: 20 }); G.sim(60); o.idle = G.state().player.stamina - 20;
    T.fresh({ hold: true }); G.press('heavy'); G.sim(1); const a = G.state().player.stamina; G.sim(30); o.acting = (G.state().player.stamina - a) * 2; o.actingState = G.state().player.state;
    T.fresh({ hold: true }); G.input({ block: true }); G.sim(6); const b0 = G.state().player.stamina; G.sim(120); o.block = (G.state().player.stamina - b0) / 2; o.blockState = G.state().player.state;
    let n = 0; while (G.state().player.state === 'block' && n < 2000) { G.sim(1); n++; } o.held = n / 60 + 2.1; o.after = G.state().player.state; o.tired = T.log('player:exhausted').length; G.sim(20); o.still = G.state().player.state; G.sim(90); o.again = G.state().player.state;
    T.fresh({ hold: true }); G.set({ stamina: 5 }); G.press('heavy'); G.sim(1); o.debt = G.state().player.debt; o.shown = G.state().player.stamina; G.sim(100); G.press('light'); G.sim(2); o.refused = T.log('player:exhausted').length; o.noAttack = T.log('player:attack').length;
    return o; });
  s.near('a light attack costs', 100 - r.light, C.P.light.stamina, .01); s.near('a heavy attack costs more', 100 - r.heavy, C.P.heavy.stamina, .01); s.near('a parry costs', 100 - r.parry, C.P.parryStamina, .01);
  s.near('regenerates per second at rest', r.idle, C.P.staminaRegen, .3); s.ok('... and while attacking', Math.abs(r.acting - C.P.staminaRegen) < .3 && r.actingState === 'attack', r.acting.toFixed(2));
  s.near('the raised shield drains net per second', r.block, C.P.staminaRegen - C.P.blockDrain, .2);
  s.ok('held until empty the arm sinks, and lifts again once rested', r.after !== 'block' && r.tired === 1 && r.still !== 'block' && r.again === 'block', `held ${r.held.toFixed(1)} s`);
  s.ok('an attack he cannot afford is paid back later, the bar never shows less than 0', r.debt < -30 && r.shown === 0, r.debt.toFixed(1));
  s.ok('without stamina he refuses', r.refused >= 1 && r.noAttack === 1);
}
s.section('shield and potion while walking');
{
  const r = await s.run(() => { const o = {}; T.fresh({ hold: true }); G.input({ move: [0, 1], block: true }); G.sim(40); let p = G.state().player; o.block = { state: p.state, speed: p.speed, upper: p.upperClip }; G.input({ move: [0, 1], block: false }); G.sim(3); o.lowered = G.state().player.state; o.events = T.log('player:block').map(e => e.on);
    T.fresh({ hold: true }); G.set({ hp: 300 }); G.input({ move: [0, 1] }); G.sim(20); G.press('potion'); G.sim(25); p = G.state().player; o.drink = { state: p.state, speed: p.speed, hp: p.hp, potions: p.potions }; const until = G.until("s.player.potions === 4", 4); o.healed = { hp: until?.player.hp, t: until?.player.t }; G.sim(120); o.afterDrink = G.state().player;
    // five potions, then none
    const hp = []; for (let i = 0; i < 6; i++) { G.set({ hp: 100 }); G.press('potion'); G.sim(150); hp.push(G.state().player.hp); } o.hp = hp; o.left = G.state().player.potions; o.empty = T.log('player:drink').filter(e => e.phase === 'empty').length;
    T.fresh({ hold: true }); G.set({ hp: 700 }); G.press('potion'); G.sim(150); o.cap = G.state().player.hp; return o; });
  s.ok('walks with the shield up', r.block.state === 'block' && Math.abs(r.block.speed - C.P.blockSpeed) < .05, r.block); s.ok('lowers it on release', r.lowered !== 'block' && r.events.join() === 'true,false', r.events.join());
  s.ok('walks while drinking', r.drink.state === 'drink' && Math.abs(r.drink.speed - C.P.drinkSpeed) < .05, r.drink); s.ok('not healed before the flask is at the lips', r.drink.hp === 300 && r.drink.potions === 5);
  s.near('a potion restores half of the health', r.healed.hp - 300, 400, .01); s.ok('goes on normally afterwards', r.afterDrink.state === 'move');
  s.ok('five potions in all, the sixth try finds the flask empty', r.hp.slice(0, 4).every(x => x === 500) && r.hp[4] === 100 && r.left === 0 && r.empty >= 1, r.hp.join(' ')); s.near('never above full health', r.cap, 800, 0);
}
s.section('walls and bodies');
{
  const r = await s.run(() => { const F = G.w.arena.data.floor, R = G.CFG.player.radius, inside = p => { let m = 1e9; for (let i = 0; i < F.length; i++) { const a = F[i], b = F[(i + 1) % F.length]; let nx = b[1] - a[1], nz = a[0] - b[0]; const l = Math.hypot(nx, nz); nx /= l; nz /= l; const s0 = -(a[0] * nx + a[1] * nz) > 0 ? 1 : -1; m = Math.min(m, ((p.x - a[0]) * nx + (p.z - a[1]) * nz) * s0); } return m; };
    let worst = 1e9, close = 1e9, stuck = 0; T.fresh({ hold: true, boss: [0, 0, 180], player: [0, -5, 0] });
    // straight across the hall again and again, into every wall, every corner and through Oswald in the middle
    let touched = new Set(), body = 0;
    for (const [x, z, to] of [[3, -11, 0], [9, 3, 270], [-9, -3, 90], [-3, 11, 180], [2, 2, 45], [2, -2, 135], [-2, -2, 225], [-2, 2, 315], [6, 6, 45], [-6, 6, 315], [6, -7, 140], [-6, -7, 220], [0, -4, 0], [.3, -8, 0]]) {
      G.teleport({ player: [x, z, to] }); G.view(to); G.input({ move: [0, 1] }); for (let i = 0; i < 270; i++) { const q = G.sim(1), d = inside(q.player) - R; worst = Math.min(worst, d); if (d < .01) touched.add(Math.round(Math.atan2(q.player.x, q.player.z) * 4)); close = Math.min(close, q.dist); if (q.dist < 1.5) body++; }
      G.input({ move: [1, .3] }); G.sim(60); worst = Math.min(worst, inside(G.state().player) - R);
    }
    // straight into the wall: the legs should not run on the spot at full speed
    T.fresh({ hold: true, player: [0, -8, 180], boss: [0, 9, 180] }); G.view(180); G.input({ move: [0, 1] }); G.sim(150); stuck = G.state().player.speed; return { worst, close, stuck, touched: touched.size, body }; });
  s.ok('never leaves the floor', r.worst > -.001 && r.worst < .01 && r.touched >= 6, `touched ${r.touched} different stretches of wall, closest ${r.worst.toFixed(4)} m`); s.ok('really ran against Oswald', r.body > 30, `${r.body} frames`); s.ok('never stands inside Oswald', r.close > C.P.radius + .95 - .03, `${r.close.toFixed(3)} m between the centres`); s.ok('stops against a wall instead of running on the spot', r.stuck < .4, r.stuck.toFixed(2));
}
s.section('rules and picture run on the same clock');
{
  const r = await s.run(() => { let worst = 0; T.fresh({ hold: true }); for (const c of ['light', 'light', 'heavy', 'parry']) { G.set({ stamina: 100 }); G.press(c); for (let i = 0; i < 45; i++) { const p = G.sim(1).player; if (p.clip && p.animClip === p.clip) worst = Math.max(worst, Math.abs(p.t - p.animT)); } G.sim(120); } return worst; });
  s.ok('event clock and animator agree', r < .0005, `${(r * 1000).toFixed(3)} ms apart`);
}
await s.end();
