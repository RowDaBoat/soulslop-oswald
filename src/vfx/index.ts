/** All visual effects, two complete sets: souls (GPU particles, baked fluid flipbooks, HDR light) and retro (pixel sprites). Both listen to the same events and to the same watcher of the fight. */
import type { Frame, IVfx, StyleName, World } from '../core/types';
import { squeeze } from '../render/squeeze';
import { loadRetroTextures, loadSoulsTextures } from './core/assets';
import { Ctx } from './core/ctx';
import { Rig } from './core/rig';
import { findSides, readSides } from './core/sides';
import { Stage } from './core/stage';
import { RetroSet } from './retro';
import { SoulsSet } from './souls';
import { simplifierReady } from './souls/mace';
import { Debris } from './souls/debris';
import { LockPoint } from './souls/marker';

export function createVfx(): IVfx {
  let ctx: Ctx, rig: Rig, stage: Stage, souls: SoulsSet, retro: RetroSet, debris: Debris, lock: LockPoint, style: StyleName = 'souls', ready = false;
  const tick = (dt: number, real: number) => { ctx.t += dt; ctx.w += real; ctx.time.value = ctx.t; ctx.wall.value = ctx.w; };
  /** time goes by for everything on screen */
  const pass = (dt: number, real: number) => { debris.update(dt); souls.update(dt, real, style === 'souls'); retro.update(dt, real, style === 'retro'); stage.update(dt, real, souls.sword.light(), souls.mace.light()); };
  const unseen = (dt: number) => { tick(dt, dt); pass(dt, dt); };
  return {
    async init(w: World) {
      findSides(w.arena); ctx = new Ctx(w); rig = new Rig(w); stage = new Stage(ctx, rig); const [tex, px] = await Promise.all([loadSoulsTextures(), loadRetroTextures(), simplifierReady]);
      // the sheets of fire and smoke are the large ones, soft enough to be packed. Fine lines (runes, cracks) and numbers (noise, flow) stay as they are
      await squeeze(w.renderer, [tex.torch, tex.brazier, tex.dustA, tex.dustB, tex.wispA, tex.wispB, tex.burst].map(t => [t, 'mask'] as const));
      debris = new Debris(w); lock = new LockPoint(ctx); souls = new SoulsSet(ctx, rig, stage, debris, lock, tex); souls.group.add(souls.ending.threads.mesh); if (w.arena?.group) souls.drips.find(w.arena.group); retro = new RetroSet(ctx, rig, souls, lock, px); w.scene.add(souls.group, retro.group); await souls.precompile(w.renderer);
      w.events.on('reset', () => { stage.clear(); debris.clear(); }); style = w.style ?? style; ready = true;
    },
    setStyle(s) { style = s; },
    update(f: Frame) {
      if (!ready || f.probe) return; readSides(ctx.world.arena);
      if (ctx.behind(f)) { ctx.update(); rig.update(1 / 60, ctx.t); rig.update(1 / 60, ctx.t); /* twice: they stand where they are now and did not fly there */ ctx.catchUp(f, unseen); }
      tick(f.dt, f.realDt); ctx.update(); rig.update(f.dt, ctx.t); lock.update(f.realDt); pass(f.dt, f.realDt); ctx.saw(f);
    },
  };
}
