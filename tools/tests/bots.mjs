// Whole battles, fought by bots that press the same buttons as a human, late and with a trembling hand. Skill decides who wins, both endings are reached
// by real play, the bot itself presses the button to retry, and nothing breaks on the way. Those with a single idea (strike without end, hide behind the shield, walk round him)
// are the balance: none of these ideas may be the best way to play, and none that a Soulslike teaches may be hopeless.
import { start, fmt } from './lib.mjs';
const s = await start('bots');
const FIGHTS = Number(process.env.FIGHTS) || 20;
await s.run(() => {
  T.battle = (skill, seed, cap = 420) => {
    G.bot(null); G.set({ passive: false, immortal: false }); G.g.flow.fightNow(); G.seed(seed); G.clearLog(); G.bot(skill, seed); const F = G.w.arena.data.floor; let out = 0, bad = 0, close = 0, n = 0; const t0 = G.state().t;
    while (G.state().flow === 'fight' && n < cap * 4) { const q = G.sim(15); n++; for (const v of [q.player.x, q.player.z, q.boss.x, q.boss.z, q.cam.x, q.cam.y, q.cam.z]) if (!Number.isFinite(v)) bad++; for (const b of [q.player, q.boss]) { let c = false; for (let i = 0, j = F.length - 1; i < F.length; j = i++) if ((F[i][1] > b.z) !== (F[j][1] > b.z) && b.x < (F[j][0] - F[i][0]) * (b.z - F[i][1]) / (F[j][1] - F[i][1]) + F[i][0]) c = !c; if (!c) out++; } if (q.dist < 4.5) close++; }
    const q = G.state(), h = G.hits(), c = f => h.filter(f).length, k = {}; for (const e of h) if (e.target === 'player') k[e.kind] = (k[e.kind] ?? 0) + 1;
    return { win: q.flow === 'victory', over: q.flow !== 'fight', t: q.t - t0, hp: q.player.hp, boss: q.boss.hp, potions: 5 - q.player.potions, swings: T.log('player:attack').length, dealt: c(e => e.target === 'boss' && e.kind !== 'circlet'), hit: c(e => e.target === 'player' && e.outcome === 'hit'), blocked: c(e => e.outcome === 'blocked'), parried: c(e => e.outcome === 'parried'), late: c(e => e.outcome === 'parry_failed'), broken: T.log('player:guardbreak').length, kinds: k, attacks: T.log('boss:telegraph').length, out, bad, close: close / n };
  };
});
const table = {}, all = [], few = Math.min(FIGHTS, 8), mean = (r, f) => r.reduce((a, x) => a + f(x), 0) / r.length;
for (const [skill, n] of [['dummy', 1], ['brawler', few], ['masher', FIGHTS], ['masher_right', FIGHTS], ['masher_left', FIGHTS], ['masher_heavy', FIGHTS], ['masher_mixed', FIGHTS], ['shield', FIGHTS], ['circler', FIGHTS], ['novice', FIGHTS], ['average', FIGHTS], ['good', few], ['expert', few]]) {
  const r = await s.run(([skill, n]) => Array.from({ length: n }, (_, i) => T.battle(skill, 1000 + i * 17)), [skill, n]); table[skill] = r; all.push(...r); const m = f => fmt(Math.round(mean(r, f) * 10) / 10);
  console.log(`       ${skill.padEnd(12)} wins ${String(r.filter(x => x.win).length).padStart(2)}/${String(n).padEnd(2)} ${m(x => x.t).padStart(5)} s  swings ${m(x => x.swings).padStart(4)}, hits ${m(x => x.dealt).padStart(4)}  taken ${m(x => x.hit).padStart(4)}  blocked ${m(x => x.blocked).padStart(4)}  parried ${m(x => x.parried).padStart(4)}  too late ${m(x => x.late).padStart(3)}  guard broken ${m(x => x.broken).padStart(3)}  potions ${m(x => x.potions)}  health left ${m(x => x.hp).padStart(5)}  his attacks ${m(x => x.attacks)}`);
}
const wins = k => table[k].filter(x => x.win).length / table[k].length, pct = k => `${(wins(k) * 100).toFixed(0)} %`, time = k => mean(table[k].filter(x => x.win), x => x.t), missed = k => 1 - mean(table[k], x => x.dealt) / mean(table[k], x => x.swings);
s.ok('every battle ends', all.every(x => x.over), `longest ${Math.max(...all.map(x => x.t)).toFixed(0)} s`);
s.ok('nobody ever leaves the hall', all.every(x => x.out === 0)); s.ok('no number breaks', all.every(x => x.bad === 0));
s.ok('who stands still dies', wins('dummy') === 0, `after ${table.dummy[0].t.toFixed(0)} s, ${table.dummy[0].hit} hits`);
s.ok('who strikes into every opening and never defends mostly dies', wins('brawler') <= .5, pct('brawler'));
for (const k of ['masher', 'masher_right', 'masher_left', 'masher_heavy', 'masher_mixed']) s.ok(`who clicks without end and drinks at his feet does not get through (${k})`, wins(k) <= .4, `${pct(k)} won`);
s.ok('who hides behind the shield and strikes twice in every opening can win, but it costs him', wins('shield') >= .35 && mean(table.shield, x => x.broken) >= 1 && mean(table.shield, x => x.hit) >= 8, `${pct('shield')} won, guard broken ${fmt(mean(table.shield, x => x.broken))} times, ${fmt(mean(table.shield, x => x.hit))} hits taken`);
s.ok('who only walks to the right is hit', mean(table.circler, x => x.hit) >= 10, `${fmt(mean(table.circler, x => x.hit))} times`);
s.ok('an average player who knows him mostly wins, and has to work for it', wins('average') >= .6 && time('average') > 80 && time('average') < 160, `${pct('average')} won, ${time('average').toFixed(0)} s each`);
s.ok('an expert mostly wins', wins('expert') >= .75 && time('expert') > 60, `${pct('expert')} won, ${time('expert').toFixed(0)} s each`); s.ok('a novice mostly loses, but sees the second half', wins('novice') <= .5 && table.novice.filter(x => x.boss <= 1050).length / table.novice.length > .33, `${pct('novice')} won`);
s.ok('careful swings find him', ['shield', 'average', 'good', 'expert'].every(k => missed(k) < .15), ['shield', 'average', 'good', 'expert'].map(k => `${k} ${(missed(k) * 100).toFixed(0)} %`).join(', ') + ' miss');
s.ok('he uses his whole repertoire', ['mace_down', 'mace_up', 'mace_circle', 'mace_slam', 'shockwave', 'circlet'].every(k => all.some(x => x.kinds[k])), Object.entries(all.reduce((a, x) => { for (const [k, v] of Object.entries(x.kinds)) a[k] = (a[k] ?? 0) + v; return a; }, {})).map(e => e.join(' ')).join(', '));
{
  // the bot goes on by itself: ending, prompt, button, entrance, next fight
  const r = await s.run(() => { G.g.flow.fightNow(); G.clearLog(); G.bot('dummy', 5); let n = 0; for (let i = 0; i < 60 * 260 && T.log('flow').filter(e => e.state === 'fight').length < 2; i++) { G.sim(1); n++; } G.bot(null); return { flow: T.log('flow').map(e => e.state).join(' '), hp: G.state().player.hp, t: n / 60 }; });
  s.ok('two evenings in a row without anybody touching the controls', /defeat retry_prompt intro fight defeat retry_prompt intro fight/.test(r.flow), r.flow);
}
await s.end();
