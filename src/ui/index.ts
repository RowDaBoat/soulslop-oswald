/** Hud, menus, banners and loading screen in two looks. Owner: ui. */
import type { IHud } from '../core/types';
import { Hud } from './hud';

/** parent: only the test page passes one */
export function createHud(parent?: HTMLElement): IHud { return new Hud(parent ?? document.body); }
