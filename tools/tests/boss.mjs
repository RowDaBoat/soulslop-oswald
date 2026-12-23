// Oswald: twice as tall, the light sequence in its order with the quarter of a second and the step that reaches the player, direction locks, the heavy
// with its wave, where the mace lands, nobody walks out of it, the answer to greed, pressure between attacks, choice by distance and chance without
// boring repeats, the turning point at half life, the way he falls.
import { start, fmt } from './lib.mjs';
const s = await start('boss');
const C = await s.run(() => ({ B: G.CFG.boss, O: Object.fromEntries(['mace_light', 'mace_heavy', 'circlet', 'stagger'].map(c => [c, G.g.boss.character.animator.meta(c)])) }));
const ev = (clip, n, k) => C.O[clip].events.find(e => e.n === n && (k === undefined || e.data?.k === k))?.t;

s.section('size');
{
  const r = await s.run(() => { T.fresh({ hold: true }); G.sim(30); const v = G.g.player.pos.clone(), h = c => { c.worldPos('head', v); return v.y; }; return h(G.g.boss.character) / h(G.g.player.character); });
  s.ok('twice as tall as the knight', Math.abs(r - 2) < .15, fmt(r));
}
s.section('the light sequence');
{
  const r = await s.run(() => { const run = (d, side) => { T.fresh({ hold: true, player: [side, 0, 0], boss: [0, d, 180] }); G.set({ immortal: true }); G.sim(20); G.clearLog(); G.bossAttack('mace_light'); const t0 = G.state().t, S = []; const seg = { base: G.g.player.pos.clone(), tip: G.g.player.pos.clone() };
      for (let i = 0; i < 900; i++) { const q = G.sim(1); if (q.boss.state !== 'attack') break; G.g.boss.character.weapon(seg); const to = Math.atan2(q.player.x - q.boss.x, q.player.z - q.boss.z); S.push({ c: q.boss.t, x: q.boss.x, z: q.boss.z, yaw: q.boss.yaw, off: T.wrap(to - q.boss.yaw), d: q.dist, k: q.boss.striking, tr: q.boss.tracking, tx: seg.tip.x, ty: seg.tip.y, tz: seg.tip.z }); }
      return { S, t0, log: G.log.filter(e => /^boss:|^hit/.test(e.k) && e.k !== 'boss:step').map(e => ({ t: e.t - t0, k: e.k, kind: e.kind, on: e.on, attack: e.attack })) }; };
    const slim = r => ({ log: r.log, S: r.S.filter((_, i) => i % 2 === 0) }); return { near: slim(run(3, 0)), steps: [2, 3, 4, 5].map(d => { const q = run(d, 0).S, at = k => q.find(x => x.k === k); const a = [...q].reverse().find(x => x.k === 'mace_down'), b = at('mace_up'); return a && b ? { d, before: a.d, moved: Math.hypot(b.x - a.x, b.z - a.z), after: b.d } : { d }; }) }; });
  const L = r.near.log, S = r.near.S, first = (k, f = () => true) => L.find(e => e.k === k && f(e))?.t, T0 = ev('mace_light', 'hit_on', 'mace_down');
  s.ok('announces itself', first('boss:telegraph') < .05 && T0 >= .8, `${fmt(T0)} s from the first movement to the blow`);
  const order = L.filter(e => /impact|drag|trail/.test(e.k)).map(e => e.k.slice(5) + (e.on === undefined ? '' : e.on ? '+' : '-')).join(' '); s.ok('strikes down, drags the mace, strikes up, then the circle', /^trail\+ .*impact.*drag\+ .*drag-/.test(order) && ev('mace_light', 'hit_on', 'mace_up') > ev('mace_light', 'drag_off') - .3 && ev('mace_light', 'hit_on', 'mace_circle') > ev('mace_light', 'hit_on', 'mace_up'), order);
  // the pause: the head of the mace rests on the floor
  const down = ev('mace_light', 'impact', 'mace_down'), go = C.O.mace_light.events.find(e => e.n === 'drag_on')?.t ?? 9; s.near('waits a quarter of a second after the first strike (clip)', go - down, C.B.lightStrikePause, .07);
  const lockT = C.O.mace_light.events.find(e => e.n === 'track_off').t, hold = S.filter(q => q.c > lockT + .02 && q.c < ev('mace_light', 'hit_off') - .02), turn = Math.max(...hold.map(q => q.yaw)) - Math.min(...hold.map(q => q.yaw)); s.ok('the direction of the first strike is locked', turn < 1e-6, `${fmt(turn)} rad between lock and impact`);
  for (const q of r.steps) s.ok(`steps up to a player who stood ${q.d} m away`, q.after !== undefined && q.after < 3.9 && q.moved > .4 && (q.before > 2.6 || q.moved < 1), `${fmt(q.before)} m before the step, moved ${fmt(q.moved)} m, ${fmt(q.after)} m at the second strike`);
}
s.section('he follows with his eyes, then he is committed');
{
  const r = await s.run(() => { const o = {}; for (const attack of ['mace_light', 'mace_heavy']) { T.fresh({ hold: true, player: [0, 0, 0], boss: [0, 3.4, 180] }); G.set({ immortal: true }); G.press('lock'); G.sim(30); G.clearLog(); G.bossAttack(attack); G.input({ move: [1, 0] }); let worst = 0, turned = 0, y0 = null, dodge = null; const m = G.g.boss.character.animator.meta(attack), off = m.events.find(e => e.n === 'track_off').t, hit = m.events.find(e => e.n === 'hit_off').t; for (let i = 0; i < 500; i++) { const q = G.sim(1), a = Math.abs(T.wrap(Math.atan2(q.player.x - q.boss.x, q.player.z - q.boss.z) - q.boss.yaw)); if (q.boss.t > .4 && q.boss.t < off) worst = Math.max(worst, a); if (q.boss.t >= off + .02 && q.boss.t < hit) { y0 = y0 ?? q.boss.yaw; turned = Math.max(turned, Math.abs(q.boss.yaw - y0)); } if (q.boss.t > hit) break; } o[attack] = { worst: worst / T.deg, turned: turned / T.deg, hits: G.hits().filter(h => h.kind !== 'shockwave').length }; } G.input(null); return o; });
  for (const [k, v] of Object.entries(r)) s.ok(`${k}: keeps facing a strafing player until the lock, not one degree afterwards`, v.worst < 25 && v.turned < .01, `at most ${v.worst.toFixed(1)} deg behind, ${v.turned.toFixed(2)} deg after the lock, ${v.hits ? 'hit him' : 'missed him'}`);
}
s.section('the mace falls on the knight, not behind him');
{
  const r = await s.run(() => { const out = []; for (const attack of ['mace_light', 'mace_heavy']) for (const d of [1.4, 2, 2.3, 2.6, 2.9, 3.4, 4.4]) { T.fresh({ hold: true, player: [0, -4, 0], boss: [0, -4 + d, 180] }); G.set({ immortal: true }); G.press('lock'); G.sim(40); G.teleport({ player: [0, -4, 0], boss: [0, -4 + d, 180] }); G.clearLog(); G.bossAttack(attack); let near = 9, off = null; const q0 = G.state().boss.z;
        for (let i = 0; i < 300 && off === null; i++) { const q = G.sim(1), h = T.log('boss:impact')[0]; near = Math.min(near, q.dist); if (h) off = Math.hypot(h.point[0] - q.player.x, h.point[2] - q.player.z); } out.push({ attack, d, off, near, back: G.state().boss.z - q0 }); } return out; });
  for (const a of ['mace_light', 'mace_heavy']) { const l = r.filter(x => x.attack === a); s.ok(`${a}: lands within .4 m of his middle from 2 to 4.4 m, ${a === 'mace_light' ? 'less than a metre' : 'the same'} when they touch`, l.every(x => x.off < (x.d < 2 && a === 'mace_light' ? .9 : .4)), l.map(x => `${x.d} m: ${fmt(x.off)}`).join(', ')); }
  s.ok('too near he makes room, and never goes through him', r.every(x => x.near > 1.33 && (x.d > 2 || x.back > .5)), r.filter(x => x.d <= 2).map(x => `${x.d} m: ${fmt(x.back)} back`).join(', '));
}
s.section('nobody walks out of the light sequence, and nobody makes him harmless');
{
  const r = await s.run(() => { const o = { safe: [], calm: [] };
    // he begins to walk round him when the mace goes up
    for (const phase of [1, 2]) for (const [name, mv] of [['right', [1, 0]], ['right and forward', [1, .6]], ['left', [-1, 0]], ['left and forward', [-1, .6]]]) for (const d of [1.6, 2.5, 3.5, 5]) { T.fresh({ hold: true, player: [0, -2 + d, 180], boss: [0, -2, 0] }); G.set({ immortal: true }); G.g.boss.phase = phase; G.press('lock'); G.sim(40); G.teleport({ boss: [0, -2, 0] }); G.clearLog(); G.bossAttack('mace_light'); for (let i = 0; i < 280 && G.state().boss.state === 'attack'; i++) { G.input({ move: i > 20 ? mv : [0, 0] }); G.sim(1); } G.input(null); if (!G.hits().some(h => h.kind === 'mace_up' || h.kind === 'mace_circle')) o.safe.push(`${name} from ${d} m in phase ${phase}`); }
    // he clings to him and trots round
    for (const phase of [1, 2]) for (const side of [1, -1]) for (const deg of [0, 10, 20, 30]) { T.fresh({ passive: false, seed: deg + side, player: [0, -1.5, 0], boss: [0, 0, 180] }); G.set({ immortal: true }); if (phase === 2) { G.set({ bossHp: 900 }); G.g.boss.phase = 2; } G.press('lock'); let calm = 0, most = 0; for (let i = 0; i < 60 * 25; i++) { G.input({ move: [side * Math.cos(deg * T.deg), Math.sin(deg * T.deg)] }); const q = G.sim(1); if (i < 120) continue; calm = q.boss.state === 'pressure' ? calm + 1 : 0; most = Math.max(most, calm); } G.input(null); o.calm.push(most / 60); } return o; });
  s.ok('walking round him from any distance, both ways, both phases: the stroke across or the circle finds him', r.safe.length === 0, r.safe.join('; ') || '32 tries'); s.ok('clinging to him and trotting round does not keep him from striking', Math.max(...r.calm) < 2.5, `longest calm ${fmt(Math.max(...r.calm))} s in 16 fights of 25 s`);
}
s.section('greed has an answer');
{
  const r = await s.run(() => { const go = (attack, blows) => { const l = []; for (let seed = 1; seed <= 6; seed++) { T.fresh({ passive: true, seed, player: [0, -4, 0], boss: [0, -1.6, 180] }); G.set({ immortal: true }); G.bossAttack(attack); G.passive(false); let end = null, n = 0; const last = [...G.g.boss.character.animator.meta(attack).events].reverse().find(e => e.n === 'hit_off').t;
        for (let i = 0; i < 700; i++) { const q = G.state(), t = q.boss.t; if (q.boss.state === 'attack' && end === null && t > last) end = q.t; if (end !== null && n < blows && q.t > end + n * .25) { G.g.boss.suffer(100, G.g.player.pos.clone().set(0, 0, 1), .8); n++; } const k = T.log('boss:telegraph').length; if (k > 1) { l.push(G.state().t - end); break; } G.sim(1); } } return l.reduce((a, b) => a + b, 0) / l.length; };
    return Object.fromEntries(['mace_light', 'mace_heavy'].map(a => [a, [go(a, 1), go(a, 3)]])); });
  for (const [k, [one, three]] of Object.entries(r)) s.ok(`after ${k}: who strikes once has his time, who goes on striking has not`, one > 1.6 && three < one - .6, `next attack ${fmt(one)} s after the last blow, or ${fmt(three)} s`);
}
s.section('the punish window after a parry');
{
  const r = await s.run(() => { const seen = []; for (let i = 0; i < 3; i++) { T.fresh({ hold: true, player: [0, 0, 0], boss: [0, 3, 180] }); G.bossAttack('mace_light'); G.sim(20 + i * 10); G.g.boss.parried(G.g.player.pos); let n = 0; while (G.state().boss.state === 'stagger' && n < 600) { G.sim(1); n++; } seen.push(n / 60); } return seen; });
  s.ok(`he reels for about ${C.B.parryStagger} s`, r.every(x => Math.abs(x - C.B.parryStagger) < .25), r.map(fmt).join(' '));
}
s.section('pressure');
{
  const r = await s.run(() => { const o = {}; T.fresh({ player: [0, -9, 0], boss: [0, 7, 180] }); const d = []; let face = 0; for (let i = 0; i < 900; i++) { const q = G.sim(1); d.push(q.dist); if (i > 60) face = Math.max(face, Math.abs(T.wrap(Math.atan2(q.player.x - q.boss.x, q.player.z - q.boss.z) - q.boss.yaw))); } o.closed = d.findIndex(x => x < 4.5) / 60; const late = d.slice(480); o.lo = Math.min(...late); o.hi = Math.max(...late); o.face = face / T.deg;
    // round him: does he circle?
    let x0 = null, ang = 0, last = null; for (let i = 0; i < 900; i++) { const q = G.sim(1), a = Math.atan2(q.boss.x - q.player.x, q.boss.z - q.player.z); if (last !== null) ang += Math.abs(T.wrap(a - last)); last = a; } o.around = ang / T.deg; void x0;
    // somebody who runs away all the time
    T.fresh({ passive: false, player: [0, -8, 0], boss: [0, 5, 180], seed: 11 }); G.set({ immortal: true }); let far = 0, n = 0; for (let i = 0; i < 2700; i++) { const q = G.state(), dx = q.player.x - q.boss.x, dz = q.player.z - q.boss.z, D = Math.hypot(dx, dz), R = Math.hypot(q.player.x, q.player.z); let a = Math.atan2(dx, dz); if (R > 7) { const t1 = Math.atan2(-q.player.z, q.player.x), t2 = Math.atan2(q.player.z, -q.player.x), c = t => Math.cos(t - a); a = c(t1) > c(t2) ? t1 : t2; } G.look(a); G.input({ move: [0, 1] }); G.sim(1); n++; if (D > 11) far++; } G.input(null); o.far = far / n; o.fleeHits = G.hits().reduce((a, h) => a + h.damage, 0); o.fleeAttacks = T.log('boss:telegraph').length; return o; });
  s.ok('walks the player down', r.closed > 0 && r.closed < 7, `from 16 m to 4.5 m in ${fmt(r.closed)} s`); s.ok('and stays on him', r.lo > 1.3 && r.hi < 5, `${fmt(r.lo)} to ${fmt(r.hi)} m`); s.ok('circles while he waits', r.around > 60, `${r.around.toFixed(0)} deg in 15 s`); s.ok('never turns his back', r.face < 30, `${r.face.toFixed(1)} deg`);
  s.ok('45 s of running away do not work', r.far < .5 && r.fleeHits >= 500 && r.fleeAttacks >= 6, `${(r.far * 100).toFixed(0)} % of the time beyond 11 m, ${r.fleeAttacks} attacks, ${r.fleeHits} damage taken`);
}
s.section('choice of the attack');
{
  const r = await s.run(() => { const o = { by: {}, rep: 0, twice: 0, n: 0 }; const B = G.g.boss;
    // what he picks from a standing start at each distance, 200 times
    for (const d of [2.2, 4, 6.5, 9.5]) { const c = { mace_light: 0, mace_heavy: 0, circlet: 0 }; G.seed(d * 100); B.farTime = 0; for (let i = 0; i < 200; i++) { B.history.length = 0; c[B.choose(d)]++; } o.by[d] = c; }
    // a long real fight against somebody who stands there
    T.fresh({ passive: false, player: [0, 0, 0], boss: [0, 5, 180], seed: 5 }); G.set({ immortal: true }); const gaps = []; let end = null; for (let i = 0; i < 60 * 240; i++) { const q = G.sim(1); if (i % 200 === 0) G.teleport({ player: [q.player.x * .5, q.player.z * .5] }); if (q.boss.state === 'attack') { if (end !== null) { gaps.push((q.t - end)); end = null; } } else if (end === null && B.history.length) end = q.t; }
    const h = B.history; o.n = h.length; for (let i = 1; i < h.length; i++) { if (h[i] === h[i - 1]) o.rep++; if (i > 1 && h[i] === h[i - 1] && h[i] === h[i - 2]) o.twice++; } o.kinds = h.reduce((a, k) => (a[k] = (a[k] || 0) + 1, a), {}); gaps.sort((a, b) => a - b); o.gap = [gaps[0], gaps[gaps.length >> 1], gaps[gaps.length - 1]];
    const w = d => { B.history.length = 0; return B.weights(d); }; o.w = [w(2.5), w(9)];
    // the same seed gives the same fight, another seed another one
    const seq = seed => { T.fresh({ passive: false, player: [0, 0, 0], boss: [0, 5, 180], seed }); G.set({ immortal: true }); G.sim(60 * 40); return B.history.join(); }; o.same = seq(7) === seq(7); o.other = seq(7) !== seq(8); return o; });
  const p = d => { const c = r.by[d]; return `${d} m: light ${c.mace_light / 2} %, heavy ${c.mace_heavy / 2} %, circlets ${c.circlet / 2} %`; }; for (const d of Object.keys(r.by)) console.log('       ' + p(d));
  s.ok('near he prefers the mace, far the circlets', r.by['2.2'].circlet < 30 && r.by['9.5'].circlet > 100 && r.by['2.2'].mace_light > r.by['9.5'].mace_light + 50); s.ok('never only one possibility', Object.values(r.by).every(c => Object.values(c).filter(x => x > 5).length >= 2));
  s.ok('never the same three times in a row, rarely twice', r.twice === 0 && r.rep / r.n < .25, `${r.n} attacks in 240 s, ${r.rep} repeats, ${JSON.stringify(r.kinds)}`); s.ok('pauses between attacks', r.gap[1] > .3 && r.gap[2] < 5, `shortest ${fmt(r.gap[0])}, usual ${fmt(r.gap[1])}, longest ${fmt(r.gap[2])} s`); s.ok('chance decides, but repeatably', r.same && r.other);
}
s.section('half of his life is gone');
{
  const r = await s.run(() => { const B = G.g.boss, o = {}; const hurt = (n = 100) => { if (B.suffer(n, G.g.player.pos.clone().set(0, 0, 1), .8)) B.die(); };
    // what happens from the blow on: the states he goes through, when he announces the second phase, what follows
    const go = (before, wound) => { T.fresh({ passive: false, player: [0, -4, 0], boss: [0, -1, 180], seed: 4 }); G.set({ immortal: true, bossHp: 1100 }); before(); G.clearLog(); const at = G.state().t, st = []; let k = 0, took = 0, phase = null; for (let i = 0; i < 900; i++) { if (i === 0) hurt(); const q = G.state(); if (st.at(-1)?.[0] !== q.boss.state) st.push([q.boss.state, q.t - at, q.boss.attack]); if (phase === null && q.boss.phase === 2) phase = q.boss.state; if (wound && q.boss.state === 'roar' && ++k % 30 === 0) { hurt(); took++; } if (st.length > 1 && q.boss.state === 'attack' && st.at(-1)[1] > .1 && phase) break; G.sim(1); }
      const L = k => T.log(k); return { st, events: L('boss:phase').map(e => +(e.t - at).toFixed(2)), rise: L('boss:rise').length, phase, took, hp: B.hp, next: L('boss:telegraph').at(-1)?.attack, gap: L('boss:telegraph').at(-1)?.t - at - st.at(-2)?.[1] }; };
    o.calm = go(() => B.pause(3), true); o.attack = go(() => { G.bossAttack('mace_light'); G.sim(40); }); o.reel = go(() => { G.bossAttack('mace_light'); G.sim(40); B.parried(G.g.player.pos); G.sim(20); });
    // the blow that takes half his life may be his last
    T.fresh({ passive: false, player: [0, -4, 0], boss: [0, -1, 180] }); G.set({ bossHp: 1100 }); G.bossAttack('mace_light'); G.sim(30); hurt(); G.sim(5); hurt(1000); G.sim(400); o.dead = [B.state, B.phase, T.log('boss:phase').length]; return o; });
  const path = x => x.st.map(q => q[0]).join(' > ');
  s.ok('he turns on the player at once with a gesture, and the slam follows', path(r.calm) === 'pressure > roar > attack' && r.calm.next === 'mace_heavy' && r.calm.st[1][1] < .1, r.calm.st.map(q => `${q[0]} ${fmt(q[1])}`).join(', '));
  s.ok('the second phase is announced once, when the gesture begins', [r.calm, r.attack, r.reel].every(x => x.events.length === 1 && x.phase === 'roar' && Math.abs(x.events[0] - x.st.find(q => q[0] === 'roar')[1]) < .05), [r.calm, r.attack, r.reel].map(x => x.events.join()).join(' ')); s.ok('without the horn of his rising', [r.calm, r.attack, r.reel].every(x => x.rise === 0));
  s.ok('he can be wounded meanwhile, but nothing stops him', r.calm.took >= 3 && r.calm.hp === 1000 - 100 * r.calm.took, `${r.calm.took} blows during the gesture, ${r.calm.hp} left`);
  s.ok('a running attack is finished first', path(r.attack) === 'attack > pressure > roar > attack' && r.attack.st[1][1] > 2 && r.attack.st[2][1] - r.attack.st[1][1] < .05, path(r.attack)); s.ok('so is the time he reels', path(r.reel) === 'stagger > pressure > roar > attack' && r.reel.st[1][1] > 1.8, path(r.reel)); s.ok('whoever dies first does not roar', r.dead.join() === 'dead,1,0', r.dead.join(' '));
}
s.section('he falls before the knight, not on him');
{
  const r = await s.run(() => { const B = G.g.boss, P = G.g.player, out = [], v = P.pos.clone(); for (const [name, bz] of [['in the hall', 0], ['with his back to the wall', 11.5]]) for (const d of [1.45, 2.4]) { T.fresh({ hold: true, player: [0, bz - d, 0], boss: [0, bz, 180] }); B.die(); let jump = 0; for (let i = 0; i < 320; i++) { const x = P.pos.x, z = P.pos.z; G.sim(1); jump = Math.max(jump, Math.hypot(P.pos.x - x, P.pos.z - z)); } B.character.worldPos('head', v); const q = G.state(); out.push({ name, d, neck: Math.hypot(v.x - q.player.x, v.z - q.player.z), low: v.y, jump: jump * 60 }); }
    // burnt away he is no obstacle any more
    T.fresh({ hold: true, player: [0, -5, 0], boss: [0, 0, 180] }); B.die(); G.sim(Math.ceil((G.CFG.ending.victory.burnt + .1) * 60)); const { x, z } = B.pos; G.teleport({ player: [x, z - 3, 0] }); G.view(0); G.input({ move: [0, 1] }); G.sim(80); const q = G.state(); G.input(null); return { out, through: q.player.z - z, solid: B.solid }; });
  s.ok('there is room for all of him between his feet and the knight', r.out.every(x => x.low < .8 && x.neck > 1.05), r.out.map(x => `${x.name}, struck from ${x.d} m: ${fmt(x.neck)} m to his neck`).join('; ')); s.ok('the knight steps out of his way, he is not thrown', r.out.every(x => x.jump < 4.6), `at most ${fmt(Math.max(...r.out.map(x => x.jump)))} m/s`);
  s.ok('burnt away he is no obstacle', !r.solid && r.through > 1.5, `${fmt(r.through)} m beyond the place`);
}
s.section('below half health');
{
  const r = await s.run(() => { const run = hp => { T.fresh({ passive: false, player: [0, 0, 0], boss: [0, 5, 180], seed: 21 }); G.set({ immortal: true, bossHp: hp }); if (hp <= 1050) G.g.boss.phase = 2; const gaps = []; let end = null, sp = 1; for (let i = 0; i < 60 * 150; i++) { const q = G.sim(1); if (q.boss.state === 'attack') { sp = q.boss.speed; if (end !== null) { gaps.push(q.t - end); end = null; } } else if (end === null) end = q.t; } return { n: G.g.boss.history.length, gap: gaps.reduce((a, b) => a + b, 0) / gaps.length, sp }; };
    const a = run(2100), b = run(900); return { a, b }; });
  s.ok('attacks more often and faster', r.b.gap < r.a.gap * .8 && r.b.n > r.a.n && r.b.sp > 1.05, `pause ${fmt(r.a.gap)} > ${fmt(r.b.gap)} s, attacks in 150 s ${r.a.n} > ${r.b.n}, speed x${fmt(r.b.sp)}`);
}
s.section('the room');
{
  const r = await s.run(() => { const F = G.w.arena.data.floor, inside = p => { let m = 1e9; for (let i = 0; i < F.length; i++) { const a = F[i], b = F[(i + 1) % F.length]; let nx = b[1] - a[1], nz = a[0] - b[0]; const l = Math.hypot(nx, nz); nx /= l; nz /= l; const sg = -(a[0] * nx + a[1] * nz) > 0 ? 1 : -1; m = Math.min(m, ((p.x - a[0]) * nx + (p.z - a[1]) * nz) * sg); } return m; };
    let worst = 1e9, both = 1e9; for (const [x, z] of [[9.5, 8.5], [-9.8, 0], [0, -11.9], [-7, -11], [9.9, -9.2]]) { T.fresh({ passive: false, player: [x, z, 0], boss: [0, 0, 180], seed: 3 }); G.set({ immortal: true }); for (let i = 0; i < 1500; i++) { const q = G.sim(1); worst = Math.min(worst, inside(q.boss) - G.CFG.boss.radius); both = Math.min(both, q.dist); } } return { worst, both }; });
  s.ok('he never leaves the floor, not even in corners', r.worst > -.01, `${fmt(r.worst)} m`); s.ok('and never walks through a cornered knight', r.both > 1.3, `${fmt(r.both)} m between them`);
}
await s.end();
