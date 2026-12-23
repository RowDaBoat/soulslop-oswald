// Helpers that run INSIDE the game page (window.QA): input events, stepping, event log, a known starting situation. Shared by accept.mjs and moments.mjs.
/* -------------------------------------------------------------------------------------------------------------- inside the page */
export const IN_PAGE = () => {
  const G = window.__game, W = G.world; const log = [];
  const plain = (v, d = 0) => v == null || typeof v !== 'object' ? v : v.isVector3 ? [v.x, v.y, v.z] : typeof v.position === 'function' ? { id: v.id } : d > 2 ? null
    : Object.fromEntries(Object.entries(v).filter(([, x]) => typeof x !== 'function').map(([k, x]) => [k, plain(x, d + 1)]));
  for (const n of ['flow', 'style', 'lock', 'player:attack', 'player:block', 'player:guardbreak', 'player:parry', 'player:drink', 'player:exhausted', 'player:death', 'player:step', 'boss:telegraph', 'boss:impact', 'boss:drag',
    'boss:stagger', 'boss:rise', 'boss:death', 'boss:phase', 'hit', 'shockwave', 'circlet:conjure', 'circlet:shoot', 'circlet:burst', 'reset', 'pause']) W.events.on(n, e => log.push({ t: G.state().t, n, e: plain(e) }));
  const draw = W.render.render; const V = () => W.player.character.root.position.clone();
  const pad = { id: 'qa', index: 0, connected: false, mapping: 'standard', timestamp: 0, axes: [0, 0, 0, 0], buttons: Array.from({ length: 17 }, () => ({ pressed: false, touched: false, value: 0 })) };
  navigator.getGamepads = () => pad.connected ? [pad, null, null, null] : [null, null, null, null];
  let shift = false, buttons = 0; const held = new Set(); const cv = () => document.querySelector('canvas');
  const KEY = { KeyW: 'w', KeyA: 'a', KeyS: 's', KeyD: 'd', ShiftLeft: 'Shift', Digit1: '1', F1: 'F1', Enter: 'Enter', Space: ' ' };
  const Q = window.QA = {
    G, W, log, pad, V, S: () => G.state(), drawing(on) { W.render.render = on ? draw : () => {}; },
    key(code, down) { if (code === 'ShiftLeft') shift = down; down ? held.add(code) : held.delete(code); const e = new KeyboardEvent(down ? 'keydown' : 'keyup', { code, key: KEY[code] ?? code, bubbles: true, cancelable: true, shiftKey: shift }); (document.activeElement ?? document.body).dispatchEvent(e); return e; },
    btn(button, down) { const bit = [1, 4, 2][button]; buttons = down ? buttons | bit : buttons & ~bit; const o = { button, buttons, bubbles: true, cancelable: true, clientX: innerWidth / 2, clientY: innerHeight / 2, shiftKey: shift, view: window };
      cv().dispatchEvent(new PointerEvent(down ? 'pointerdown' : 'pointerup', { ...o, pointerId: 1, pointerType: 'mouse', isPrimary: true })); const m = new MouseEvent(down ? 'mousedown' : 'mouseup', o); cv().dispatchEvent(m); return m; },
    move(dx, dy) { const o = { movementX: dx, movementY: dy, buttons, bubbles: true, clientX: innerWidth / 2, clientY: innerHeight / 2, shiftKey: shift }; cv().dispatchEvent(new PointerEvent('pointermove', { ...o, pointerId: 1, pointerType: 'mouse' })); cv().dispatchEvent(new MouseEvent('mousemove', o)); },
    padBtn(i, down) { pad.connected = true; pad.buttons[i] = { pressed: down, touched: down, value: down ? 1 : 0 }; pad.timestamp++; }, axes(...v) { pad.connected = true; pad.axes = v; pad.timestamp++; },
    /** steps the game, calls each(i) after every step, stops early when it returns true. Result: seconds stepped */
    run(sec, each) { const n = Math.round(sec * 60); for (let i = 0; i < n; i++) { G.step(1); if (each && each(i) === true) return (i + 1) / 60; } return sec; },
    click(button, sec = 0.05) { Q.btn(button, true); Q.run(sec); Q.btn(button, false); G.step(1); },
    tap(code, sec = 0.05) { Q.key(code, true); Q.run(sec); Q.key(code, false); G.step(1); },
    tapPad(i, sec = 0.05) { Q.padBtn(i, true); Q.run(sec); Q.padBtn(i, false); G.step(1); },
    up() { for (const k of [...held]) Q.key(k, false); for (const b of [0, 1, 2]) if (buttons & [1, 4, 2][b]) Q.btn(b, false); pad.axes = [0, 0, 0, 0]; pad.buttons.forEach((_, i) => (pad.buttons[i] = { pressed: false, touched: false, value: 0 })); pad.connected = false; },
    fwd() { const f = V(); W.camRig.forward(f); return [f.x, f.z]; }, cam() { const p = W.camera.position, q = W.camera.quaternion; return { p: [p.x, p.y, p.z], q: [q.x, q.y, q.z, q.w] }; },
    got: n => log.filter(e => e.n === n).map(e => ({ t: e.t, ...e.e })),
    calm() { for (let i = 0; i < 900; i++) { const s = G.state(); if (/^(idle|move)$/.test(s.player.state) && !/^(attack|stagger|rise)$/.test(s.boss.state)) return true; G.step(1); } return false; },
    /** a known starting situation */
    reset(o = {}) {
      const { px = 0, pz = -4, bx = 0, bz = 3, look = 0, frozen = true, passive = true, seed = 1234 } = o; Q.up(); G.bossFrozen(false); G.passive(true); G.set({ playerHp: 800, stamina: 100, potions: 5, bossHp: 2100 }); G.step(1);
      const calm = Q.calm(); if (W.camRig.mode === 'target') Q.tap('ShiftLeft'); G.teleport('player', px, pz, Math.atan2(bx - px, bz - pz)); G.teleport('boss', bx, bz, Math.atan2(px - bx, pz - bz)); G.look(look, 0.2); G.bossFrozen(frozen); G.passive(passive); G.rng(seed); Q.run(.7);
      G.set({ playerHp: 800, stamina: 100, potions: 5, bossHp: 2100 }); log.length = 0; return calm;
    },
    lockOn() { if (W.camRig.mode !== 'target') Q.tap('ShiftLeft', 0); Q.run(.8); return W.camRig.mode === 'target'; },
    tip() { const s = { base: V(), tip: V() }; W.boss.character.weapon(s); return s; },
  };
  Q.drawing(false);
};

/** runs a function in the page with access to QA, returns its result */
export const ev = (p, f, arg) => p.evaluate(`(${f})(${JSON.stringify(arg ?? null)})`);
