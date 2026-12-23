import { CAMERA } from './config.camera';
import { ENDING } from './config.ending';

/** All tuning in one place. 100 damage = the "100% damage" of the design brief. */
export const DMG = 100;

export const CFG = {
  bossScale: 2.0,                         // Oswald is authored at human size and is twice as tall as the player

  player: {
    maxHp: 8 * DMG,                       // survives 8 full hits: the 8th kills
    maxStamina: 100, staminaRegen: 12,    // per second, always, also while acting
    potions: 5, potionHeal: 0.5,          // fraction of max hp
    drinkPace: 0.75,                      // speed of the drink: it heals after 1.07 s and holds him for 1.6 s
    radius: 0.42, height: 1.85,
    runSpeed: 4.6, lockForward: 3.4, lockStrafe: 3.0, lockBack: 2.6, blockSpeed: 1.8, drinkSpeed: 1.2,
    accel: 22, brake: 30, turnRate: 13,   // m/s^2, m/s^2, rad/s
    attackBrake: 9,                       // m/s^2: a swing out of the run carries its momentum through the cut ...
    attackCarry: 0.05,                    // ... until so many seconds after the contact
    runOn: 0.3,                           // s longer than usual a heavy blow out of the full run (less when he is slower) takes to come over his legs: they run on under the rising sword instead of gliding
    leap: { from: 3.9, room: 0.8 },       // this fast (m/s) and with so many metres before him, a light swing is the leap with a clip of its own. Nearer it is an ordinary one
    /** jolt: how hard the blow shakes Oswald's body (1 = a solid hit). stop: seconds the picture stands still. A full bar is one complete light chain */
    light: { damage: 1.0 * DMG, stamina: 32, jolt: 0.85, stop: 0.055 }, heavy: { damage: 2.0 * DMG, stamina: 66, jolt: 1.5, stop: 0.1 },
    /**
     * A swing carries him to whoever it is aimed at, as far as the blade is short of the body: at most `far` metres, `riposte` against somebody who reels from a parry.
     * It happens during the wind-up at `speed` m/s at most, ends before the blade is live, and never closer than `near` metres between the two roots. The blade goes `bite` metres deep.
     */
    lunge: { far: 0.6, riposte: 2.7, speed: 10, near: 1.42, bite: 0.12 },
    regrip: 0.12,                         // seconds in which a heavy blow still replaces the light one that began: shift and button rarely go down in the same instant
    attackTurnRate: 7,                    // rad/s while track_on..track_off lets him correct his aim
    comboReset: 0.4,                      // seconds after an attack until the next one starts the combo from the beginning
    assistRange: 4.6, assistAngle: 0.95,  // without lock-on a swing turns towards Oswald when he is this near (m) and roughly in front (rad)
    blockDrain: 15,                       // gross per second while the shield is up (regen still runs, so net -3/s)
    blockHitStamina: 3,                   // extra stamina per 100 blocked damage. The two decide whether the shield is a way to play: one point of either moves a player who blocks everything by some 20 % of his fights
    blockRaise: 0.08,                     // seconds until the raised shield really covers him
    blockAgain: 14,                       // stamina needed to lift the shield again after the arm gave way
    blockNegate: 0.75, parryNegate: 1.0, parryFailNegate: 0.25, parryStamina: 12,
    blockArcDeg: 140,                     // attacks from outside this frontal arc cannot be blocked or parried
    parryCatch: 0.55,                     // how far in front of the shield (m) an open parry already meets the weapon
    parryStop: 0.13, parrySlow: { to: 0.35, hold: 0.45, ease: 0.3 },   // the held breath after a parry: seconds of standstill, then slow motion (speed, seconds, the last of them easing back)
    inputBuffer: 0.35,                    // seconds a press waits when he could act but the moment is not there yet. While he is busy it waits as long as that takes
    hurtTime: 0.5,                        // a stagger holds him no longer than this, whatever the clip says: the next blow of a sequence can always be met
    hurtGrace: 0.35,                      // seconds without a second hit after a stagger
    downGrace: 0.25,                      // the same after he got up from the ground
    knockdownFrom: 1.5 * DMG,             // an unguarded blow of this much throws him to the ground
    stepBack: 4,                          // m/s, as fast as he goes backwards on his feet: out of the way of the falling giant
    /** m/s a blow throws him back, dying out at `fade` per second. Straight away from Oswald, bent by the share `bend` towards the way the weapon goes */
    knock: { bend: 0.45, parried: 1.1, blocked: 2.4, blockedPer100: 1.8, hurt: 2.6, wave: 4.2, down: 5.2, fade: 7 },
    hitStop: { from: 0.05, per100: 0.05, most: 0.15 },   // seconds the picture stands still when he is hit
  },

  boss: {
    name: 'Oswald, Gilded Dark Knight',
    maxHp: 21 * DMG,                      // 21 light hits
    radius: 0.95, walkSpeed: 2.3, turnRate: 2.6,
    accel: 5.5,
    damage: { mace_down: 1.0, mace_up: 1.0, mace_circle: 1.0, mace_slam: 2.0, shockwave: 0.75, circlet: 0.75 } as Record<string, number>,
    shockwave: { speed: 11, maxRadius: 9, height: 0.9 },
    circlet: { count: 3, speed: 8.5, turnRate: 2.4, radius: 0.34, life: 5,   // count: for information, the clip throws them with its `shoot` events
      fan: 0.42, fanFrom: [2, 7],         // rad: the throws leave alternately to the left and right and curve back in, fully from 7 m on, straight when he is nearer than 2
      blindRange: 2.9,                    // m: this near to the player they stop steering, so a late change of direction works
      lead: 0.85,                         // how well they foresee where a walking player will be
      reflectSpeed: 15, reflectTurn: 14, reflectDamage: 0.25, reflectJolt: 0.8, reflectStop: 0.06 },
    parryStagger: 2.6,                    // seconds the boss is open after a parried melee attack
    lightStrikePause: 0.25,               // "wait a quarter of a second" after the first strike of the light sequence. Target for the clip (impact to drag_on), checked by the tests: the game itself takes the pause from the clip

    /** Between attacks. Seconds of pressure; `opened` = share of them after a parry, `again` = seconds when he goes straight into the next one */
    pace: { min: 0.7, max: 1.7, opened: 0.45, again: 0.12 },
    /** The pause runs faster against somebody who drinks, stands closer than `near` or stays at his back */
    hurry: { drink: 6, behind: 2.2, close: 1.5, near: 2.1 },
    /** At his back: more than `angle` rad off his front, within `within` m, for `after` s. Then the light sequence comes whatever he had in mind: its last blow goes all the way round */
    flank: { angle: 1.1, within: 4.4, after: 0.45 },
    /** He begins an attack when the player is within `angle` rad of his front. After `patience` s he takes it less and less exactly (rad more per second), so nobody can keep him turning */
    aim: { angle: 0.55, patience: 0.35, slack: 0.9 },
    /** Who strikes him `blows` times (100 % each) since he last raised the mace gets an answer: he pauses no longer than `wait` s and leaves the recovery so many seconds after the last blow of that attack */
    greed: { blows: 2, wait: 0.05, rest: { mace_light: 0.55, mace_heavy: 1.1, circlet: 0.4 } },
    /** Chances of the three attacks at two distances (m), straight lines in between. `twice` = share left for the one he just used, `fleeing` = added to the circlets when the player stayed farther than `far` m for `after` s */
    choice: { mace_light: { d: [4.5, 8], w: [1.25, 0] }, mace_heavy: { d: [4.5, 8], w: [0.85, 0.4] }, circlet: { d: [3.2, 7.5], w: [0.1, 1.3] }, crowded: { d: [1.6, 3], w: [0.55, 1] },
      twice: 0.3, fleeing: 0.8, far: 6.5, after: 1.6 },
    /** A blow of the mace he cannot get close enough for: after `after` s he takes something that reaches (circlets with this chance, else the slam and its wave). Beyond `afar` m he does not even try to close in */
    reachFor: { after: 1.7, circlet: 0.7, afar: 5.6 },
    startSlack: { mace_light: 1, mace_heavy: -0.3, least: 2.4, run: 0.5 },   // m added to the reach when he decides that he is near enough, and the share of the steps in the clip that he counts on

    preferredRange: 3.4,
    approachSpeed: 3.4,                   // m/s when the player keeps his distance
    approachFrom: [4.5, 7.5],             // m: between these he changes from walking to that
    /** In reach (`preferredRange`, from edge[0] to edge[1] m around it) he drifts: m/s round the player, towards him at the edge, inside of it, and away from him nearer than `tooNear`. He changes the side every `change` s, with the chance `straight` he stays in front of him */
    drift: { speed: 1.15, on: 0.9, lean: 0.25, off: -0.7, tooNear: 1.75, edge: [-0.5, 0.4], change: [0.9, 2], straight: 0.25 },
    /** Farther away he does not run after anybody, he walks to where the player will be: `lead` s ahead for every metre beyond `beyond`, `most` s at most, and no more than `cut` rad off the straight way */
    hunt: { lead: 0.2, beyond: 3, most: 1.1, cut: 0.75 },
    trackRate: 2.2, chaseRate: 3.4,       // rad/s while an attack may still follow the player, and while he drags the mace after him for the stroke across
    whirl: { by: 1.4, from: 0.9, full: 1.7 },   // both turn rates grow by this much for somebody at his back: from so many rad off his front on, fully at `full`
    maceHead: 0.40, maceHaft: 0.13,       // hit radius of head and haft in world metres
    crush: 1.3,                           // m: a blow from above hits when the head of the mace has come down to here, not when the haft touches the helm
    /** Where the end of the mace shall be when it strikes: so many metres beyond the player's middle. From above it falls on his breast, so that he stands before the blast and not hidden in it. In the up-stroke, which goes across, the whole head meets him */
    land: { mace_down: -0.25, mace_slam: -0.25, mace_up: 0.45 } as Record<string, number>,
    lunge: { min: 1.05, max: 2.4, speed: 2.6 },   // m the dragging step of the light sequence covers (less only when the player is in the way), m/s of what the clip does not cover by itself
    reachOut: 0.3,                        // m he may add to the step of any other blow, to a player who backs off
    makeRoom: { speed: 1.5, accel: 6, step: 0.3 },   // too near for his mace he steps back while he raises it: m/s, m/s^2, and the share of his own step into the blow that he keeps room for
    /** The great circle: he turns after the player before it (rad/s) and goes on farther than the clip has it (rad/s), or whoever walks round with the mace stays in its gap */
    circle: { track: 2.2, spin: 2.2 },
    reel: { far: 0.36, time: 0.75 },      // thrown back by a parry: m his root may go in the first seconds, so that the first swing finds him
    /** The deadly blow drives him back, during the first `time` s and at most `most` times as far as the clip has it, so that he falls before the knight's feet: `gap` m from his neck to the knight, .6 of them are the crown. Lying he is as thick as `body` m, his legs `legs` m (radius) */
    fall: { gap: 1.35, most: 2.3, time: 1.2, body: 0.75, legs: 0.4 },
    mercy: { after: 0.35, falling: 0.3 }, // he does not go on beating a dead man: seconds after a blow until he lets go of the rest, unless the next one falls within so many seconds
    /** Below half health. He finishes what he is doing, turns on the player with a roar (turning at `face` rad/s), and the slam follows. `chain` = how often he goes straight into the next attack */
    rage: { at: 0.5, pace: 0.55, speed: 1.22, attackSpeed: 1.1, turn: 1.15, chain: 0.4, face: 1.6 },
  },

  /** What the whole picture feels with him. `damage`, `heal`, `focus`: seconds until the red of a blow, the warmth of a potion, the held breath of a parry have gone. The red is `least` + damage / `full`.
   *  Below the share `weak` of his life the colours begin to leave, at `dying` they are gone. When he falls the picture pales by `pale` within `fall` seconds, the hud lays its own veil over it */
  feel: { damage: 0.4, heal: 0.7, focus: 0.45, least: 0.2, full: 125, weak: 0.36, dying: 0.12, pale: 0.35, fall: 1.8 },

  camera: CAMERA,
  ending: ENDING,
} as const;
