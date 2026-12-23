/** The camera's part of the tuning, see config.ts. */
export const CAMERA = {
  fov: 55, pitchMin: -0.35, pitchMax: 1.05, mouse: 0.0024, stick: 2.9,
  distance: 4.6, height: 1.55,                         // free: metres behind the point it turns around, and how high that point is
  lockDistance: 5.4, lockHeight: 2.35, lockRange: 30,  // locked: metres behind that point, height of the lens, how far away an enemy may be
  lockTime: 0.6, switchTime: 0.5, orbitTime: 0.4,      // seconds a hand-over takes
} as const;
