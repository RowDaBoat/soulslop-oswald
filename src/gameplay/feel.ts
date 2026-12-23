/**
 * What the knight feels, told to the whole screen: a red flinch when a blow gets through, colour draining away when he is nearly dead or dead,
 * a warm glow when the potion works, a held breath after a parry. The renderer smooths and draws it (IRenderStack.fx).
 */
import { CFG } from '../core/config';
import { ramp, saturate, smooth } from '../core/math';
import type { Frame } from '../core/types';
import type { Game } from './context';

const F = CFG.feel;

export class Feel {
  private damage = 0; private heal = 0; private focus = 0; private death = 0;
  constructor(private g: Game) {
    const ev = g.w.events;
    ev.on('hit', h => {
      if (h.target !== 'player') return;
      if (h.outcome === 'parried') this.focus = 1; else this.damage = Math.max(this.damage, saturate(F.least + h.damage / F.full));
    });
    ev.on('player:drink', e => { if (e.phase === 'heal') this.heal = 1; });
    ev.on('reset', () => { this.damage = this.heal = this.focus = this.death = 0; });
  }
  update(f: Frame) {
    const fx = this.g.w.render.fx, p = this.g.player, dt = f.realDt; if (!fx) return;
    this.damage = Math.max(0, this.damage - dt / F.damage); this.heal = Math.max(0, this.heal - dt / F.heal); this.focus = Math.max(0, this.focus - dt / F.focus);
    if (!p.alive) this.death = Math.min(1, this.death + dt / F.fall);
    fx.damage = this.damage; fx.heal = this.heal; fx.focus = this.focus; fx.death = smooth(this.death) * F.pale;
    fx.lowHealth = p.alive ? smooth(1 - ramp(p.hp / p.maxHp, F.dying, F.weak)) : 0;
  }
}
