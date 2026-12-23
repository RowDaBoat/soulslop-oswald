// Clips inside the running fight, seen by the player's own camera: with crossfade, procedural layer, effects and hit-stop.
//   node tools/anim/ingame.mjs job.json        called by  anim game
import fs from 'node:fs'; import { ensureServer, launch, open } from '../lib/browser.mjs';
const J = JSON.parse(fs.readFileSync(process.argv[2], 'utf8')); await ensureServer(); const b = await launch(); let bad = 0;
// the clips as they are right now, not the published ones: nobody else sees unfinished work
const context = b.newContext.bind(b); b.newContext = async o => { const c = await context(o); await c.route(new RegExp(`/assets/anims/${J.who}\\.(glb|json)`), r => r.fulfill({ path: J.files + (/\.json/.test(r.request().url()) ? '.json' : '.glb') })); return c; };
const p = await open(b, `/?dev=1&seed=1&skip=1&manual=1${J.style === 'retro' ? '&style=retro' : ''}`, { width: Math.max(J.w, Math.round(J.h * 16 / 9)), height: J.h, timeout: 240000 });
if (!await p.evaluate(() => !!window.__game)) { console.error('the game did not start'); process.exit(1); }
for (const job of J.clips) {
  const t0 = Date.now(), r = await p.evaluate(({ who, w, h, dist, cols, clip: c, cells }) => {
    const G = window.__game, P = G.g.player, B = G.g.boss, me = who === 'knight' ? P : B, an = me.character.animator, picture = G.world.renderer.domElement; if (!an.has(c)) return { error: 'the game has no such clip' };
    G.input(null); delete B.press; G.g.flow.fightNow(); G.set({ passive: true, immortal: true, stamina: 100 }); G.teleport({ player: [0, -dist / 2, 0], boss: [0, dist / 2, 180] }); G.bossFrozen(true); G.view(0); if (c !== 'run_f') G.press('lock'); G.step(45);
    // --- start it the way the fight does
    const upper = () => an.upperClip === c, on = () => upper() || an.clip === c, move = { walk_f: [0, 1], run_f: [0, 1], walk_b: [0, -1], strafe_l: [-1, 0], strafe_r: [1, 0] }[c];
    const row = k => { const n = +c.at(-1); G.press(k); for (let i = 1; i < n; i++) { const a = `${k}_${i}`, open = an.meta(a).events.find(e => e.n === 'chain_open')?.t ?? .5; for (let j = 0; j < 200 && !(an.clip === a && an.clipTime > open - .1); j++) G.step(1); G.press(k); } };
    const hurt = (how, damage, kept) => P.suffer(how, damage > 150 ? 'mace_slam' : 'mace_down', damage, kept, P.pos.clone().sub(B.pos).setY(0).normalize(), B.pos.clone(), P.pos.clone().setY(1.2));
    const guard = stamina => { G.input({ block: true }); G.step(25); G.set({ stamina }); hurt('blocked', 25, 75); };
    const start = { parry: () => G.press('parry'), drink: () => { G.set({ hp: 300 }); G.press('potion'); }, block: () => G.input({ block: true }), block_hit: () => guard(100), guard_break: () => guard(1), hit_light: () => hurt('hit', 100, 0), hit_heavy: () => hurt('hit', 200, 0),
      death: () => G.kill(who === 'knight' ? 'player' : 'boss'), kneel: () => B.sleep(), rise: () => { B.sleep(); G.step(20); B.rise(); }, stagger: () => B.parried(P.pos), mace_light: () => G.bossAttack(c), mace_heavy: () => G.bossAttack(c), circlet: () => G.bossAttack(c), roar: () => { G.bossFrozen(false); B.turning = true; } }[c];
    let how = 'as in the fight';
    if (move && me === P) G.input({ move }); else if (move) { G.bossFrozen(false); const v = an.meta(c).speed; B.press = () => { const s = Math.sin(B.yaw), k = Math.cos(B.yaw); B.vel.set((s * move[1] - k * move[0]) * v, 0, (k * move[1] + s * move[0]) * v); }; }
    else if (/^(light|heavy)_\d/.test(c)) row(c.split('_')[0]); else if (start) start(); else if (c !== 'idle') { an.play(c, { fade: .15, restart: true }); how = 'played directly'; }
    let n = 0; const free = move || c === 'idle'; if (move) G.step(40); while (!free && !on() && n++ < 200) G.step(1); if (!free && !on()) return { error: 'the game never played it' }; n = 0;
    // --- take the pictures: the middle of the screen, where the fight is
    const rows = Math.ceil(cells.length / cols), out = document.createElement('canvas'); out.width = cols * w; out.height = rows * h + 20; const x = out.getContext('2d'); x.fillStyle = '#101216'; x.fillRect(0, 0, out.width, out.height);
    const time = () => free ? n / 60 : upper() ? an.upperTime : on() ? an.clipTime : 1e9; let left = null, last = 0;
    cells.forEach((q, i) => {
      if (left !== null) return; let k = 0; while (time() < q.t - .004 && k++ < 600) { last = time(); G.step(1); n++; } if (time() > 1e8) { left = Math.round(last * 60); return; }
      if (!i && !n) G.step(1); const X = (i % cols) * w, Y = Math.floor(i / cols) * h + 20; const pw = picture.width, sw = Math.min(pw, picture.height * w / h); x.drawImage(picture, (pw - sw) / 2, 0, sw, picture.height, X, Y, w, h); x.fillStyle = '#e8e8ea'; x.font = '600 16px monospace'; x.fillText(q.label, X + 6, Y + 18); x.font = '12px monospace'; x.fillStyle = '#e6bb4d'; q.marks.forEach((m, j) => x.fillText(m, X + w - 7.3 * m.length - 6, Y + 16 + 13 * j));
    });
    x.fillStyle = '#e8e8ea'; x.font = '13px monospace'; x.fillText(`${who} / ${c}   in the running game, ${how}${left === null ? '' : `, the game goes on to something else after frame ${left}`}`, 6, 14); const gait = move && [an.walkF, an.runF, an.walkB, an.strafeL, an.strafeR].find(g => g?.clip?.name === c)?.clip.gait;
    return { jpg: out.toDataURL('image/jpeg', .92), left, gait: gait ? `the game measures ${gait.measured.toFixed(2)} m/s towards ${(Math.atan2(-gait.dx, gait.dz) * 180 / Math.PI).toFixed(0)} degrees, the clip says ${gait.claimed.toFixed(2)} m/s; here it is played with ${an.stretch.toFixed(2)} x longer and ${an.pace.toFixed(2)} x quicker steps` : '' };
  }, { ...J, ...job, clips: undefined });
  if (r.error) { console.error(`${job.clip}: ${r.error}`); bad = 1; continue; } fs.writeFileSync(job.out, Buffer.from(r.jpg.split(',')[1], 'base64')); console.log(`${job.out}   (${((Date.now() - t0) / 1000).toFixed(1)} s)${r.left === null ? '' : `   the game leaves the clip after frame ${r.left}`}${r.gait ? '   ' + r.gait : ''}`);
}
for (const e of p.errors.slice(0, 8)) console.log(`(console of the game: ${e})`); process.exit(bad);
