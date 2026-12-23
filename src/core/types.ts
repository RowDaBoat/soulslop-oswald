/**
 * Shared contracts between the game's modules. Read docs/CONTRACT.md first.
 * World space: metres, Y up. Characters face +Z at yaw 0. yaw = rotation.y.
 */
import type * as THREE from 'three/webgpu';
import type { EventBus } from './events';

export type StyleName = 'souls' | 'retro';

/** Implemented by everything that looks (or sounds) different per style. Called once per swap and must not hitch:
 *  both looks are built and precompiled during init, a swap only flips visibility, materials and uniforms. */
export interface StyleAware { setStyle(style: StyleName): void }

/** dt is game time (0 while paused or in hit-stop), realDt is wall time, time is accumulated game time. */
export interface Frame { dt: number; realDt: number; time: number; frame: number;
  /** true only while gameplay samples the clips at load time (reach of each strike, length of each lunge). Nothing is on screen: characters may skip cloth. */
  probe?: boolean;
  /** true while tests and bots run the rules without ever showing the picture (`__game.sim`). Cloth and colliders may be skipped, but pose, bones, weapon and
   *  clip clocks must be exactly what they are without it. The next frame without it may settle the cloth. */
  blind?: boolean }
export interface System { update(f: Frame): void }

/* ---------------------------------------------------------------- animation */

export interface ClipEvent { t: number; n: ClipEventName; data?: Record<string, number | string> }

export type ClipEventName =
  | 'hit_on' | 'hit_off'          // weapon can deal damage
  | 'trail_on' | 'trail_off'      // weapon trail visible
  | 'whoosh'                      // swing sound
  | 'track_on' | 'track_off'      // attacker may / may not turn towards its target (track_off = direction locked)
  | 'impact'                      // weapon strikes the ground
  | 'shockwave'                   // golden shockwave leaves the impact point
  | 'conjure' | 'shoot'           // golden circlet appears in the hand / leaves it. data.i = 0..2
  | 'drag_on' | 'drag_off'        // mace is scraping along the floor
  | 'chain_open'                  // a buffered follow-up attack may start from here on
  | 'cancel'                      // the attack is over: any other action may take over
  | 'parry_on' | 'parry_off'      // successful-parry window of the parry clip
  | 'drink'                       // potion takes effect
  | 'step_l' | 'step_r'           // foot plants
  | 'land' | 'kneel' | 'thud';    // body or knee hits the floor

export interface ClipMeta {
  duration: number;
  loop: boolean;
  /** natural ground speed in m/s (world scale) for in-place locomotion clips, 0 otherwise */
  speed: number;
  events: ClipEvent[];
}
export interface ClipLibrary { fps: number; clips: Record<string, ClipMeta> }

export interface PlayOptions {
  /** crossfade in seconds */
  fade?: number; speed?: number; startAt?: number;
  /** 'full' = whole body. 'upper' = spine and up, laid over whatever the legs are doing */
  layer?: 'full' | 'upper';
  /** restart even if already playing */
  restart?: boolean;
}

export interface IAnimator {
  play(clip: string, o?: PlayOptions): void;
  /** fade an upper-body overlay out again */
  stopUpper(fade?: number): void;
  /** Locomotion blend space, only used while no full-body clip plays. x = right, z = forward, in m/s, character space. */
  setLocomotion(x: number, z: number): void;
  /** go back from a full-body clip to locomotion */
  toLocomotion(fade?: number): void;
  readonly clip: string | null; readonly clipTime: number; readonly clipDone: boolean;
  readonly upperClip: string | null; readonly upperTime: number;
  has(clip: string): boolean;
  meta(clip: string): ClipMeta;
  /** clip events, in order, exactly once per pass */
  onEvent(cb: (e: ClipEvent, clip: string) => void): void;
  /** additive jolt for hit reactions that must not interrupt the current clip. dir in world space */
  flinch(dir: THREE.Vector3, strength: number): void;
  timeScale: number;
}

export interface Segment { base: THREE.Vector3; tip: THREE.Vector3 }

/** A rigged, animated, armoured body. Knows nothing about rules. */
export interface ICharacter extends StyleAware {
  readonly id: 'knight' | 'oswald';
  readonly root: THREE.Group;                       // move and turn this one
  readonly bones: Record<string, THREE.Bone>;
  readonly animator: IAnimator;
  readonly scale: number;
  /** Root motion of the last update in world space, NOT yet applied. The controller applies it (with collision). */
  readonly rootMotion: THREE.Vector3;
  /** multiplies root motion, e.g. to stretch the boss's lunge to reach the player */
  rootMotionScale: number;
  /** current weapon in world space: blade root to tip (sword), haft centre to head centre (mace) */
  weapon(out: Segment): Segment;
  /** hides the sword and shows the flask in the right hand (knight only, no-op otherwise) */
  showFlask(on: boolean): void;
  /** head and chest turn towards a world point on top of the animation. null = off */
  lookAt(p: THREE.Vector3 | null, weight?: number): void;
  worldPos(bone: string, out: THREE.Vector3): THREE.Vector3;
  /** mixer, root motion, armour helper bones, look-at, cape simulation */
  update(f: Frame): void;
  /** Retro holds every visible pose for a few frames. Called at a contact (a hit, the mace on the floor, a parry): the next picture shows the exact pose, so that weapon, flash and
   *  wound meet. No effect in souls. */
  showNow?(): void;
  /** Optional. Called by gameplay right after a teleport (battle restart, start of the entrance): drop every running clip and overlay,
   *  zero the root motion and put cloth to rest at the new place, so that nothing streaks across the room. */
  reset?(): void;
}

/* ------------------------------------------------------------------- arena */

export interface TorchDef { pos: [number, number, number]; color: [number, number, number]; intensity: number; range: number; kind: 'wall' | 'brazier' | 'candle'; group: number }
export interface ArenaData {
  /** walkable floor as a convex polygon, CCW seen from above, [x, z] */
  floor: [number, number][];
  /** solid things standing on the floor */
  colliders: { x: number; z: number; r: number }[];
  /** closed polygon the camera must stay inside, and the height limit */
  cameraHull: [number, number][]; cameraMaxY: number;
  playerSpawn: { x: number; z: number; yaw: number };
  /** where the player walks to during the entrance before control is handed over */
  playerEntry: { x: number; z: number };
  bossSpawn: { x: number; z: number; yaw: number };
  torches: TorchDef[];
  moon: { pos: [number, number, number]; target: [number, number, number]; color: [number, number, number]; intensity: number };
}
export interface IArena extends System, StyleAware {
  readonly data: ArenaData; readonly group: THREE.Group;
  /** pushes p out of walls and colliders in place, returns true when it touched something */
  collide(p: THREE.Vector3, radius: number): boolean;
  /** The lens may stand outside the room. Then the side of the room it stands behind is not drawn. True if the thing at this place belongs to such a side:
   *  effects that hang there (flames, haze of a gate) must not be drawn either */
  isCut(x: number, z: number): boolean;
  /** The same as a soft value: a side falls into the dark within .2 s before it goes. 0 = nothing is missing there, 1 = gone. Multiply the brightness of what
   *  hangs there by 1 - darkAt */
  darkAt(x: number, z: number): number;
}

/* ------------------------------------------------------------------ combat */

export type AttackKind = 'light' | 'heavy' | 'mace_down' | 'mace_up' | 'mace_circle' | 'mace_slam' | 'shockwave' | 'circlet';
export type HitOutcome = 'hit' | 'blocked' | 'parried' | 'parry_failed';
export interface HitInfo {
  target: 'player' | 'boss'; kind: AttackKind; outcome: HitOutcome;
  /** damage actually dealt after mitigation */
  damage: number; lethal: boolean;
  point: THREE.Vector3;
  /** direction the blow travels */
  dir: THREE.Vector3;
}
export interface Projectile {
  id: number; alive: boolean;
  /** 'held' = still in the boss's hand */
  phase: 'held' | 'flying' | 'burst'; age: number;
  pos: THREE.Vector3; vel: THREE.Vector3; radius: number;
  /** true after the player parried it: it flies back to the boss and bursts there */
  reflected?: boolean;
}
export interface ShockwaveState { id: number; alive: boolean; center: THREE.Vector3; radius: number; maxRadius: number; age: number }
export interface ICombat extends System {
  readonly projectiles: readonly Projectile[];
  readonly shockwaves: readonly ShockwaveState[];
}

/** something the camera can lock on to */
export interface Targetable { id: string; label: string; alive: boolean; position(out: THREE.Vector3): THREE.Vector3 }

/** player states: enter idle move attack block parry drink hurt knockdown guardbreak dead */
export interface IPlayer extends System {
  readonly character: ICharacter;
  hp: number; readonly maxHp: number; stamina: number; readonly maxStamina: number; potions: number; readonly maxPotions: number;
  readonly state: string; readonly blocking: boolean; readonly alive: boolean;
}
/** boss states: dormant rise pressure attack stagger roar dead */
export interface IBoss extends System {
  readonly character: ICharacter;
  hp: number; readonly maxHp: number; readonly state: string; readonly alive: boolean;
  readonly targets: readonly Targetable[];
  /** 1, then 2 from half health on: faster, meaner */
  readonly phase: 1 | 2;
  /** Title screen only. 0..1: how far the kneeling Oswald has raised his helm to look into the lens. His eyes and his fire wake as far as that. Missing = 0 */
  gaze?: number;
}

/* ----------------------------------------------------------------- camera */

export interface ICameraRig extends System {
  readonly mode: 'orbit' | 'target' | 'cinematic';
  readonly target: Targetable | null;
  /** horizontal forward of the camera, unit length */
  forward(out: THREE.Vector3): THREE.Vector3;
  shake(amount: number, duration?: number): void;
}

/* ------------------------------------------------------------ presentation */

export interface IVfx extends System, StyleAware { init(w: World): Promise<void> }
export interface IAudio extends System, StyleAware {
  /** the sounds of the look that is shown */
  init(w: World): Promise<void>;
  /** the sounds of the other look, all of them. They fall in when they are here */
  prepare(style: StyleName): Promise<void>;
  /** in a browser it must be called from a user gesture, the program calls it when the sounds are there */
  unlock(): void;
  setVolume(v: number): void;
}
export interface IHud extends System, StyleAware { init(w: World): void }

export type MaterialRole = 'character' | 'arena' | 'prop';
export interface IRenderStack extends StyleAware {
  readonly style: StyleName;
  /** Optional. When present, gameplay takes the renderer from here instead of making a plain one. Called before init(), init awaits renderer.init(). */
  createRenderer?(): THREE.WebGPURenderer;
  init(w: World): Promise<void>;
  /** Gives every mesh below root its two looks (souls and retro) and keeps them for the swap. */
  adopt(root: THREE.Object3D, role: MaterialRole): void;
  /** Compiles one look, or both without an argument, so that nothing hitches later. Call after everything is in the scene. May run while the other look is being shown. */
  precompile(style?: StyleName): Promise<void>;
  /** this look is compiled and can be shown without a pause. Missing = always */
  isReady?(style: StyleName): boolean;
  render(f: Frame): void;
  resize(w: number, h: number): void;
  /** Full-screen feedback, 0..1 each, in both looks. Set the target value, the renderer smooths it (about 0.1 s).
   *  damage: red edges and colour fringes, set to 1 on a hit and let it fall. lowHealth: pulsing red edge, the world loses colour. death: grey and dark.
   *  heal: warm golden edge. focus: tighter vignette for parry and other great moments. */
  readonly fx: { damage: number; lowHealth: number; death: number; heal: number; focus: number };
}

/* ------------------------------------------------------------------- flow */

export type FlowState = 'loading' | 'title' | 'intro' | 'fight' | 'victory' | 'defeat' | 'retry_prompt';

export interface World {
  renderer: THREE.WebGPURenderer; scene: THREE.Scene; camera: THREE.PerspectiveCamera;
  events: EventBus; render: IRenderStack; arena: IArena; player: IPlayer; boss: IBoss; combat: ICombat;
  camRig: ICameraRig; vfx: IVfx; audio: IAudio; hud: IHud; flow: FlowState; style: StyleName;
  /** game time stands still because the player let go of the mouse. See the 'pause' event */
  paused: boolean;
  /** what the player touched last, for the button prompts. See the 'device' event */
  device: 'mouse' | 'gamepad';
}
