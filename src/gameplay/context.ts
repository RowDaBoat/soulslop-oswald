/** What the parts of the gameplay know about each other. `w` is the public side every module sees, the rest stays in here. */
import type { World } from '../core/types';
import type { Input } from '../core/input';
import type { GameLoop } from '../core/loop';
import type { Random } from '../core/math';
import type { Player } from './player';
import type { Boss } from './boss';
import type { Combat } from './combat';
import type { CameraRig } from './camera';
import type { Flow } from './flow';

export interface Game {
  w: World; input: Input; loop: GameLoop; rng: Random;
  player: Player; boss: Boss; combat: Combat; cam: CameraRig; flow: Flow;
  /** ?passive=1: Oswald walks but never strikes */
  passive: boolean;
  /** ?manual=1: a script moves the world. The mouse is not captured and losing the window does not pause */
  manual: boolean;
}
