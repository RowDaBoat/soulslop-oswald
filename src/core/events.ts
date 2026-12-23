import type * as THREE from 'three/webgpu';
import type { AttackKind, FlowState, HitInfo, Projectile, ShockwaveState, StyleName, Targetable } from './types';

/** Gameplay announces what happened, presentation (vfx, audio, hud, camera shake) reacts. Never the other way round. */
export interface GameEvents {
  'flow': { state: FlowState; prev: FlowState };
  'style': { style: StyleName };
  'lock': { target: Targetable | null; prev: Targetable | null };

  'player:attack': { kind: 'light' | 'heavy'; combo: number };
  'player:whoosh': { kind: 'light' | 'heavy' };
  'player:trail': { on: boolean; kind: 'light' | 'heavy' };
  'player:block': { on: boolean };
  'player:guardbreak': { point: THREE.Vector3 };
  'player:parry': {};                                    // attempt started
  'player:drink': { phase: 'start' | 'heal' | 'empty' | 'interrupted'; left: number };
  'player:step': { point: THREE.Vector3; speed: number };
  'player:exhausted': {};                                // tried to act without stamina
  'player:death': {};

  'boss:telegraph': { attack: 'mace_light' | 'mace_heavy' | 'circlet' };
  'boss:whoosh': { kind: AttackKind };
  'boss:trail': { on: boolean; kind: AttackKind };
  'boss:impact': { point: THREE.Vector3; kind: AttackKind; power: number };   // mace meets floor
  'boss:drag': { on: boolean };
  'boss:step': { point: THREE.Vector3 };
  'boss:stagger': { point: THREE.Vector3 };              // was parried
  'boss:rise': {};
  'boss:death': {};

  'hit': HitInfo;
  'shockwave': ShockwaveState;
  'circlet:conjure': Projectile;
  'circlet:shoot': Projectile;
  'circlet:burst': Projectile & { by: 'player' | 'wall' | 'timeout' | 'parry' | 'block' | 'boss' };   // 'boss' = a parried one came back to him

  /* added by gameplay */
  /** A new battle is being set up (also before the first one). Drop everything transient: particles, trails, decals, ringing sounds. */
  'reset': {};
  /** Oswald's second phase begins: sent when his gesture for it starts (he ends the running attack first), not at the blow that took him below half health */
  'boss:phase': { phase: 1 | 2 };
  /** the last touched input device changed */
  'device': { device: 'mouse' | 'gamepad' };
  /** a knee or a whole armoured body hits the floor (deaths, knockdown, Oswald's stagger) */
  'thud': { who: 'player' | 'boss'; kind: 'kneel' | 'thud' | 'land'; point: THREE.Vector3 };
  /** the entrance gate behind the player opens (start of the entrance) or falls shut (the player is inside) */
  'gate': { open: boolean };

  /* added by ui */
  /** gameplay -> hud while flow is 'loading': 0..1 over everything (download, build, shader compile). bytes: [arrived, in all] while files are still on their way */
  'loading': { progress: number; label?: string; bytes?: [number, number] };
  /** gameplay -> everyone: game time stopped or runs again. The hud shows the pause panel, audio may duck. */
  'pause': { on: boolean };
  /** hud -> gameplay: the player used a control of the pause panel */
  'ui:command': { cmd: 'resume' | 'retry' };
  /** hud -> sound: another entry of the pause panel was chosen, or its value has changed */
  'ui:move': {};
  /** gameplay -> hud: the game cannot start or go on. The hud says so in plain words over everything and offers to load the page again.
   *  nogpu: no WebGPU here. lost: the graphics device is gone. assets: a file is missing. error: anything else */
  'failure': { kind: 'nogpu' | 'lost' | 'assets' | 'error'; detail: string };
  /** gameplay -> hud: the first stray key during the long entrance. A second one within `seconds` skips it: say so */
  'skip:ask': { seconds: number };
  /** gameplay -> hud: this look was asked for but is still being compiled, the swap follows by itself ('style' comes then) */
  'style:wait': { style: StyleName };
}

type Handler<T> = (e: T) => void;

export class EventBus {
  private map = new Map<string, Set<Handler<any>>>();
  on<K extends keyof GameEvents>(k: K, h: Handler<GameEvents[K]>): () => void {
    let s = this.map.get(k); if (!s) this.map.set(k, (s = new Set())); s.add(h);
    return () => s!.delete(h);
  }
  emit<K extends keyof GameEvents>(k: K, e: GameEvents[K]): void {
    const s = this.map.get(k); if (!s) return;
    for (const h of s) { try { h(e); } catch (err) { console.error(`[event ${k}]`, err); } }
  }
}
