/**
 * How every sound sits in the mix. The recordings themselves are made by art/audio/build, all at a comparable loudness, so 'db' is the mix.
 * Distances in metres. 0 dB is about as loud as the mace on the floor.
 */
export interface SoundDef {
  db: number;
  /** random pitch, plus or minus so many semitones */ pitch?: number;
  /** random level, plus or minus dB */ vary?: number;
  /** so many at once, the oldest gives way */ max?: number;
  /** shortest time between two of them, seconds */ gap?: number;
  /** share that goes into the hall, 0..1 */ hall?: number;
  /** full level up to this distance, then falling. roll 1 = like a point source, 0 = everywhere the same */ near?: number; roll?: number;
  /** who survives when there are too many voices */ prio?: number;
  /** the interface: no position, no room, no pause */ bus?: 'ui';
}

export const SOUNDS = {
  /* the knight */
  sw_light:      { db: -6.5, pitch: 1.2, vary: 1.5, hall: .16, max: 3, prio: 4 },
  sw_heavy:      { db: -5, pitch: .8, vary: 1, hall: .22, max: 2, prio: 5 },
  sw_ghost:      { db: -19, pitch: .6, vary: 1.5, hall: .5, max: 3, prio: 2 },
  hit_light:     { db: -.5, pitch: .9, vary: 1.2, hall: .3, max: 3, prio: 7 },
  hit_heavy:     { db: -2, pitch: .6, vary: .8, hall: .38, max: 2, prio: 8 },
  hit_finisher:  { db: -1.5, pitch: .5, vary: .6, hall: .45, max: 2, prio: 8 },
  shield_up:     { db: -12, pitch: 1, vary: 1.5, hall: .12, max: 2, prio: 3 },
  shield_down:   { db: -15, pitch: 1, vary: 1.5, hall: .1, max: 2, prio: 2 },
  block:         { db: -2.5, pitch: .8, vary: 1, hall: .3, max: 2, prio: 8 },
  block_heavy:   { db: -.5, pitch: .5, vary: .6, hall: .4, max: 2, prio: 9 },
  parry:         { db: 2, pitch: .35, vary: .4, hall: .5, max: 2, prio: 10 },
  parry_fail:    { db: -3, pitch: .6, vary: .8, hall: .3, max: 2, prio: 8 },
  parry_try:     { db: -9, pitch: 1, vary: 1.5, hall: .15, max: 2, prio: 4 },
  guard_break:   { db: -.5, pitch: .4, vary: .5, hall: .42, max: 1, prio: 9 },
  step:          { db: -12.5, pitch: 1.4, vary: 2, hall: .14, max: 4, gap: .09, prio: 2 },
  plate:         { db: -18, pitch: 1.6, vary: 2.5, hall: .1, max: 4, gap: .06, prio: 1 },
  cloth:         { db: -20, pitch: 1.6, vary: 2.5, hall: .06, max: 3, gap: .08, prio: 1 },
  player_hit:    { db: -1.5, pitch: .6, vary: .8, hall: .34, max: 2, prio: 9 },
  p_hurt:        { db: -7, pitch: .5, vary: 1, hall: .25, max: 1, gap: .25, prio: 7 },
  p_effort:      { db: -12, pitch: .6, vary: 1.5, hall: .18, max: 1, gap: .3, prio: 4 },
  p_heavy:       { db: -8.5, pitch: .5, vary: 1, hall: .24, max: 1, gap: .3, prio: 5 },
  p_death:       { db: -5, pitch: .3, vary: .5, hall: .45, max: 1, prio: 9 },
  p_breath:      { db: -9.5, pitch: .5, vary: 1, hall: .1, max: 1, gap: 2.2, prio: 4 },
  body_fall:     { db: -5, pitch: .6, vary: 1, hall: .35, max: 2, prio: 6 },
  body_kneel:    { db: -8, pitch: .8, vary: 1, hall: .25, max: 2, prio: 4 },
  uncork:        { db: -6.5, pitch: .5, vary: 1, hall: .1, max: 1, prio: 5 },
  drink:         { db: -8, pitch: .4, vary: 1, hall: .08, max: 1, prio: 5 },
  heal:          { db: -7, pitch: 0, vary: .5, hall: .45, max: 1, prio: 6 },
  flask_empty:   { db: -9, pitch: .6, vary: 1, hall: .12, max: 1, gap: .3, prio: 4 },
  flask_drop:    { db: -10, pitch: .5, vary: 1, hall: .2, max: 1, prio: 4 },
  heart:         { db: -7, pitch: .15, vary: .4, hall: 0, max: 2, prio: 6 },

  /* Oswald */
  b_step:        { db: -7.5, pitch: .9, vary: 1.3, hall: .34, near: 7, roll: .7, max: 3, gap: .12, prio: 5 },
  b_plate:       { db: -17, pitch: 1.2, vary: 2, hall: .25, near: 6, roll: .8, max: 3, gap: .1, prio: 2 },
  mace_whoosh:   { db: -4.5, pitch: .8, vary: 1, hall: .3, near: 7, roll: .6, max: 2, prio: 7 },
  mace_circle:   { db: -3, pitch: .5, vary: .8, hall: .36, near: 7, roll: .6, max: 2, prio: 8 },
  mace_glow:     { db: -17, pitch: .5, vary: 1, hall: .5, near: 7, roll: .6, max: 2, prio: 3 },
  mace_hit:      { db: -1.5, pitch: .7, vary: .8, hall: .42, near: 8, roll: .5, max: 3, prio: 9 },
  mace_slam:     { db: 0, pitch: .4, vary: .4, hall: .5, near: 10, roll: .4, max: 2, prio: 10 },
  mace_drag:     { db: -6.5, hall: .3, near: 7, roll: .7, max: 1, prio: 5 },
  shockwave:     { db: -3, pitch: .4, vary: .5, hall: .5, near: 9, roll: .4, max: 2, prio: 8 },
  conjure:       { db: -7.5, pitch: .5, vary: .8, hall: .5, near: 7, roll: .6, max: 3, prio: 6 },
  throw:         { db: -6, pitch: .6, vary: .8, hall: .4, near: 7, roll: .6, max: 3, prio: 6 },
  circlet_loop:  { db: -14, hall: .4, near: 3.5, roll: 1, max: 4, prio: 5 },
  circlet_burst: { db: -3, pitch: .6, vary: .8, hall: .5, near: 6, roll: .7, max: 3, prio: 7 },
  tell_light:    { db: -9, pitch: .4, vary: .8, hall: .4, near: 8, roll: .5, max: 1, prio: 7 },
  tell_heavy:    { db: -7, pitch: .3, vary: .8, hall: .45, near: 8, roll: .5, max: 1, prio: 7 },
  tell_circlet:  { db: -10, pitch: .3, vary: .8, hall: .5, near: 8, roll: .5, max: 1, prio: 7 },
  b_grunt:       { db: -7, pitch: .6, vary: 1, hall: .42, near: 7, roll: .6, max: 1, gap: .5, prio: 6 },
  b_hurt:        { db: -6.5, pitch: .6, vary: 1, hall: .42, near: 7, roll: .6, max: 1, gap: .5, prio: 6 },
  b_roar:        { db: -6.5, pitch: .25, vary: .5, hall: .6, near: 12, roll: .4, max: 1, prio: 9 },
  b_stagger:     { db: -4, pitch: .4, vary: .6, hall: .5, near: 8, roll: .5, max: 1, prio: 8 },
  b_death:       { db: -2.5, pitch: .2, vary: .3, hall: .6, near: 12, roll: .4, max: 1, prio: 10 },
  b_laugh:       { db: -7, pitch: .2, vary: .5, hall: .65, near: 12, roll: .4, max: 1, prio: 6 },
  b_kneel:       { db: -4, pitch: .5, vary: .8, hall: .42, near: 9, roll: .5, max: 2, prio: 7 },
  b_fall:        { db: -1, pitch: .3, vary: .5, hall: .55, near: 10, roll: .4, max: 2, prio: 9 },

  /* the room */
  gate_open:     { db: -5.5, pitch: .2, hall: .5, near: 7, roll: .6, max: 1, prio: 7 },
  gate_close:    { db: -2, pitch: .2, hall: .6, near: 9, roll: .5, max: 1, prio: 8 },
  torch:         { db: -23, hall: .1, near: 1.6, roll: 1.15, max: 12, prio: 0 },
  drip:          { db: -19, pitch: 2, vary: 4, hall: .7, near: 5, roll: .6, max: 4, prio: 0 },
  chain:         { db: -20, pitch: 1.2, vary: 3, hall: .7, near: 6, roll: .5, max: 2, prio: 0 },
  groan:         { db: -20, pitch: 1, vary: 3, hall: .8, near: 9, roll: .3, max: 1, prio: 0 },

  /* interface */
  lock_on:       { db: -9, pitch: .1, max: 1, prio: 6, bus: 'ui' },
  lock_off:      { db: -12, pitch: .1, max: 1, prio: 5, bus: 'ui' },
  ui_confirm:    { db: -6, max: 1, prio: 6, bus: 'ui' },
  ui_start:      { db: -4, max: 1, prio: 8, bus: 'ui' },
  ui_pause:      { db: -11, max: 1, prio: 6, bus: 'ui' },
  ui_style:      { db: -11, max: 1, prio: 6, bus: 'ui' },
} as const satisfies Record<string, SoundDef>;

export type SoundId = keyof typeof SOUNDS;
