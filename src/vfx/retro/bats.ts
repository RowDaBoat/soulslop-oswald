/** A few bats live under the vault. They cross the moonbeam and the windows, and a slam or his roar drives them up into the ribs. */
import type { Sprite, Sprites } from './sprites';

interface Bat { s: Sprite; /** where it is on its round, radians */ at: number; round: number; high: number; speed: number; /** 1 = in panic, dies away */ fear: number }

export class Bats {
  private readonly list: Bat[];
  constructor(s: Sprites, n = 6) {
    this.list = Array.from({ length: n }, (_, i) => {
      const q = s.hold('bat', .56);
      q.near = 0; q.whole = .6; q.layer = 0; q.from = i; q.fps = 1e-6; // `from` is its own clock: the wings beat faster when it is afraid
      return { s: q, at: i * 1.13, round: 4.6 + (i * 7 % 5) * .5, high: 4.7 + (i * 3 % 4) * .6, speed: (i % 2 ? -1 : 1) * (.34 + i * .035), fear: 0 };
    });
  }
  scare(): void { for (const b of this.list) b.fear = 1; }
  clear(): void { for (const b of this.list) b.fear = 0; }
  update(dt: number): void {
    for (const b of this.list) {
      const q = b.s, a = (b.at += dt * b.speed * (1 + b.fear * 2.4)), r = b.round + Math.sin(a * 2.3 + b.high) * 1.2;
      b.fear = Math.max(0, b.fear - dt * .4);
      q.x = Math.cos(a) * r; q.z = .5 + Math.sin(a + .4) * r * 1.15; q.y = b.high + Math.sin(a * 3.1) * .4 + b.fear * 1.1;
      q.from += dt * (9 + 9 * b.fear);
    }
  }
}
