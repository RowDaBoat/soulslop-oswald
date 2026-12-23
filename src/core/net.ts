/**
 * Fetches all files of the game at once, right at the start, and counts their bytes for the loading bar.
 * three's loaders find what has arrived through DefaultLoadingManager, everybody else through request(): nothing is asked for twice.
 */
import { DefaultLoadingManager } from 'three/webgpu';
import type { StyleName } from './types';

/**
 * Below assets/, with a rough size in kB (the true one comes with the answer of the server). Who adds, renames, removes or replaces a file changes this list as well,
 * tools/tests/flow.mjs compares it with the files and with what a start really asks for, and says what to put in. A file that is missing here still works, it only comes later and the bar knows nothing about it.
 */
const FILES: Record<string, Record<string, number>> = {
  env: { 'arena.json': 4, 'reflection.hdr': 1703, 'lm_direct.webp': 5257, 'lm_indirect.hdr': 11779, 'dungeon.glb': 35029 },
  characters: { 'knight.glb': 18292, 'oswald.glb': 26541 },
  anims: { 'knight.json': 7, 'oswald.json': 8, 'knight.glb': 460, 'oswald.glb': 541 },
  retro: { 'list.json': 1 },
  'vfx/retro': { 'fx.json': 9, 'fx.png': 211, 'mist.png': 14 },
  'vfx/souls': {
    'burst_magic_a.webp': 179, 'cracks_a.webp': 64, 'cracks_b.webp': 67, 'fire_brazier_a.webp': 159, 'fire_torch_a.webp': 149, 'flow.png': 189, 'noise.png': 198, 'runes.webp': 99,
    'smoke_burst_a.webp': 166, 'smoke_burst_b.webp': 163, 'smoke_wisp_a.webp': 48, 'smoke_wisp_b.webp': 48,
  },
  audio: {
    'audio.json': 10, 'souls.m4a': 3824, 'battle-souls.m4a': 2598, 'rage-souls.m4a': 1825, 'dungeon-souls.m4a': 549, 'victory-souls.m4a': 236, 'defeat-souls.m4a': 231,
    'retro.m4a': 1369, 'battle-retro.m4a': 2558, 'rage-retro.m4a': 1671, 'dungeon-retro.m4a': 528, 'victory-retro.m4a': 130, 'defeat-retro.m4a': 108,
  },
};
/** The painter of the pixel pictures writes down himself which there are (names without .png), so nobody has to copy them into the table */
const LIST = 'retro/list.json', PICTURE = 8;
const BASE = `${import.meta.env.BASE_URL}assets/`, TRIES = 3;

interface Item { path: string; size: number; got: number; /** the title does not wait for it */ later: boolean; lost: boolean; /** somebody has asked for it */ used: boolean; blob: Promise<Blob | null> }
/** exported for the test */
export const items: Item[] = [];
/** what has arrived, for three's loaders: the full address -> a blob: address */
const local = new Map<string, { item: Item; blob: string }>();
const full = (url: string) => new URL(url, document.baseURI).href;
/** the share of the last call, and the bytes that were here then */
let share = 0, seen = 0;

/** Pictures and models that three's loaders unpack: how many are done, how many they know of, and how many were done at the last mark */
const work = { done: 0, all: 0, from: 0 };
DefaultLoadingManager.onProgress = (_url, done, all) => { work.done = done; work.all = all; };
/** Share of them that is done since the last mark. A model of 35 MB keeps the loaders busy for a while after its last byte. */
export const unpacked = () => work.all > work.from ? (work.done - work.from) / (work.all - work.from) : 0;
export const mark = () => { work.from = work.done; };

/** Starts everything. The sounds of the look that is not shown come last, nobody can hear them before the title. */
export function download(shown: StyleName): void {
  const other = shown === 'souls' ? 'retro' : 'souls';
  for (const [dir, files] of Object.entries(FILES)) for (const [name, kB] of Object.entries(files)) items.push(item(`${dir}/${name}`, kB, dir === 'audio' && name.includes(other)));
  // small ones first: a browser opens six connections to a plain server, a big file would block one of them for all others
  items.sort((a, b) => Number(a.later) - Number(b.later) || a.size - b.size);
  for (const i of items) i.blob = get(i);
  DefaultLoadingManager.setURLModifier(url => { const here = local.get(full(url)); if (!here) return url; here.item.used = true; return here.blob; });
}

const item = (path: string, kB: number, later = false): Item => ({ path, size: kB * 1000, got: 0, later, lost: false, used: false, blob: Promise.resolve(null) });

async function get(i: Item): Promise<Blob | null> {
  for (let n = 1; ; n++) {
    let again = true;
    try {
      const r = await fetch(BASE + i.path, { priority: i.later ? 'low' : 'auto' }), type = r.headers.get('content-type') ?? '';
      // the dev server answers unknown paths with a web page
      if (!r.ok || !r.body || type.startsWith('text/html')) { again = r.status >= 500; throw new Error(`HTTP ${r.status}, ${type || 'no type'}`); }
      // of a packed answer the server tells the packed length, but counted is what comes out
      if (!r.headers.get('content-encoding')) i.size = Number(r.headers.get('content-length')) || i.size;
      const parts: Uint8Array<ArrayBuffer>[] = [], body = r.body.getReader(); i.got = 0;
      for (let p = await body.read(); !p.done; p = await body.read()) { parts.push(p.value); i.got += p.value.length; }
      i.size = i.got; const blob = new Blob(parts, { type });
      if (i.path === LIST) for (const name of JSON.parse(await blob.text()) as string[]) { const x = item(`retro/${name}.png`, PICTURE); items.push(x); x.blob = get(x); }
      if (!i.path.startsWith('audio/')) local.set(full(BASE + i.path), { item: i, blob: URL.createObjectURL(blob) });
      return blob;
    } catch (e) {
      if (again && n < TRIES) { await new Promise(ok => setTimeout(ok, 700 * n)); continue; }
      console.warn(`[net] assets/${i.path} did not arrive: ${e instanceof Error ? e.message : String(e)}`);
      i.got = i.size; i.lost = true; return null;
    }
  }
}

/** Waits for all files of the list whose path matches. Gives back the ones that could not be fetched. */
export async function arrived(which: RegExp): Promise<string[]> {
  const mine = () => items.filter(i => which.test(i.path));
  for (let n = 0; n < mine().length;) { n = mine().length; await Promise.all(mine().map(i => i.blob)); }   // a list that arrives brings more of them
  return mine().filter(i => i.lost).map(i => i.path);
}

/**
 * Bytes here and bytes in all of what the title waits for. What is left of the bar is shared out among the bytes that are still to come:
 * so it neither goes back nor waits when a file is bigger than the list says, or when a line breaks and its file begins again.
 */
export function bytes(): [number, number] {
  let got = 0, all = 0; for (const i of items) if (!i.later) { got += Math.min(i.got, i.size); all += i.size; }
  if (got > seen) share += (1 - share) * (got - seen) / (all - seen);
  seen = got; return [share * all, all];
}

/** Like fetch() for a file below assets/, but gives what is here already. Hands out every file once, its memory is free afterwards. */
export async function request(path: string): Promise<Response> {
  const i = items.find(x => x.path === path), blob = i ? await i.blob : null;
  if (i && blob) { i.used = true; i.blob = Promise.resolve(null); return new Response(blob); }
  const r = await fetch(BASE + path); if (!r.ok) throw new Error(`HTTP ${r.status} for assets/${path}`); return r;
}

/** The world is built: lets go of everything that the loaders have taken. */
export function release(): void {
  DefaultLoadingManager.setURLModifier(undefined); for (const x of local.values()) URL.revokeObjectURL(x.blob); local.clear();
  for (const i of items) if (!i.path.startsWith('audio/')) i.blob = Promise.resolve(null);
}
