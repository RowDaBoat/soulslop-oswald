/** Camera values for the full-screen passes. A quad has its own dummy camera, so the real one is copied here once per frame. */
import * as THREE from 'three/webgpu';
import { cameraPosition, dot, float, fract, interleavedGradientNoise, length, mix, positionWorld, renderGroup, screenCoordinate, smoothstep, uniform, vec2, vec3, vec4 } from './tsl';

const uni = (v: any, t?: string): any => uniform(v, t).setGroup(renderGroup);

export const view = {
  /** size of the scene picture and of the final picture in pixels */
  size: uni(new THREE.Vector2(1, 1)), out: uni(new THREE.Vector2(1, 1)),
  /** tan of the half angles, sub-pixel offset in clip space and in pixels */
  tan: uni(new THREE.Vector2(1, 1)), jitter: uni(new THREE.Vector2()), jitterPx: uni(new THREE.Vector2()),
  near: uni(.05), far: uni(200),
  toView: uni(new THREE.Matrix4()), toWorld: uni(new THREE.Matrix4()), pos: uni(new THREE.Vector3()),
  /** last frame, without jitter */
  prevVP: uni(new THREE.Matrix4()), prevToView: uni(new THREE.Matrix4()),
  /** 0 on the first frame and after cuts: no history to trust */
  history: uni(0),
  time: uni(0),
  /** scales the distances of `lensGap`: 1 = the camera of the game, nearly 0 = staged shots and close-ups, nothing melts */
  gap: uni(.001),
  /** middle of the knight, for `lensLine` */
  knight: uni(new THREE.Vector3()),
};

/** frame counter for noise that the temporal filter averages out. Stays 0 when nothing accumulates (retro, no TAA). */
export const noiseFrame = uni(0);
/** 0..1 screen noise, different every frame */
export const frameNoise = (seed = 0): any => fract(interleavedGradientNoise(screenCoordinate.xy.add(seed * 17.31)).add(noiseFrame.mul(.61803398875)));

/** Things right in front of the lens melt away in a fine dither: gone at `none` metres, whole at `all`. So a camera that is pushed against a wall looks past the torch there and
 *  not into it, and nobody sees the inside of a helmet. For `material.maskNode` */
export const lensGap = (none: any, all: any, noise: any): any => smoothstep(view.gap.mul(none), view.gap.mul(all), length(positionWorld.sub(cameraPosition))).greaterThan(noise);

/** Oswald thins out where he stands between the lens and the knight, so that nobody who fights without the lock loses sight of himself. `on` 1 = this body does it. For `material.maskNode` */
export const lensLine = (on: any, noise: any): any => {
  const to: any = view.knight.sub(cameraPosition), p: any = positionWorld.sub(cameraPosition), t: any = dot(p, to).div(dot(to, to));
  const off: any = length(p.sub(to.mul(t)).mul(vec3(1, .58, 1))).div(t.max(.05)); // distance from the line, measured where the knight stands
  return mix(1, mix(.16, 1, smoothstep(.45, 1.05, off).max(smoothstep(.74, .88, t))), on.mul(view.gap)).greaterThan(noise);
};

/** view-space Z (negative) of a depth buffer value */
export const viewZOf = (d: any): any => view.near.mul(view.far).div(view.far.sub(view.near).mul(d).sub(view.far));
/** view-space position of a screen uv (v down) at view depth z (negative) */
export const viewPos = (st: any, z: any): any => vec3(vec2(st.x.mul(2).sub(1), float(1).sub(st.y.mul(2))).sub(view.jitter).mul(view.tan).mul(z.negate()), z);
/** screen uv of a view-space position */
export const screenOf = (p: any): any => {
  const n = p.xy.div(p.z.negate()).div(view.tan).add(view.jitter);
  return vec2(n.x.mul(.5).add(.5), float(.5).sub(n.y.mul(.5)));
};
export const toWorld = (p: any): any => view.toWorld.mul(vec4(p, 1)).xyz;

const vp = new THREE.Matrix4(), shift = new THREE.Matrix4(), savedInv = new THREE.Matrix4();
/** projection of this frame before the sub-pixel offset */
export const unjittered = new THREE.Matrix4();
const lastPos = new THREE.Vector3(1e9, 0, 0), lastDir = new THREE.Vector3(), dir = new THREE.Vector3();
let havePrev = false;

const halton = (i: number, base: number): number => {
  let f = 1, r = 0;
  for (let k = i; k > 0; k = Math.floor(k / base)) { f /= base; r += f * (k % base); }
  return r;
};
/** offsets inside the pixel for the temporal filter */
const OFFSETS = Array.from({ length: 32 }, (_, i) => [halton(i + 1, 2) - .5, halton(i + 1, 3) - .5] as const);

/** copies the camera, notices cuts, shifts the projection by a part of a pixel */
export function beginView(cam: THREE.PerspectiveCamera, w: number, h: number, frame: number, jitter: boolean): void {
  // three gives a camera the depth range of WebGPU only when something is drawn with it, the values below are read before that
  if (cam.coordinateSystem !== THREE.WebGPUCoordinateSystem) { cam.coordinateSystem = THREE.WebGPUCoordinateSystem; cam.updateProjectionMatrix(); }
  cam.updateMatrixWorld();
  view.size.value.set(w, h);
  view.near.value = cam.near;
  view.far.value = cam.far;
  view.toView.value.copy(cam.matrixWorldInverse);
  view.toWorld.value.copy(cam.matrixWorld);
  view.pos.value.setFromMatrixPosition(cam.matrixWorld);
  const P = cam.projectionMatrix.elements;
  view.tan.value.set(1 / P[0], 1 / P[5]);

  // after a cut or a jump of the camera the last picture is useless
  dir.set(0, 0, -1).transformDirection(cam.matrixWorld);
  const cut = !havePrev || view.pos.value.distanceTo(lastPos) > 1.6 || dir.dot(lastDir) < .8;
  view.history.value = cut ? 0 : 1;
  lastPos.copy(view.pos.value);
  lastDir.copy(dir);
  unjittered.copy(cam.projectionMatrix);
  savedInv.copy(cam.projectionMatrixInverse);
  if (cut) {
    view.prevVP.value.multiplyMatrices(unjittered, cam.matrixWorldInverse);
    view.prevToView.value.copy(cam.matrixWorldInverse);
  }

  const o = OFFSETS[frame % OFFSETS.length], jx = jitter ? o[0] : 0, jy = jitter ? o[1] : 0;
  view.jitterPx.value.set(jx, jy);
  view.jitter.value.set(-2 * jx / w, 2 * jy / h);
  if (jitter) {
    cam.projectionMatrix.premultiply(shift.makeTranslation(view.jitter.value.x, view.jitter.value.y, 0));
    cam.projectionMatrixInverse.copy(cam.projectionMatrix).invert();
  }
}
/** gives the camera back as it was and remembers it for the next frame */
export function endView(cam: THREE.PerspectiveCamera): void {
  cam.projectionMatrix.copy(unjittered);
  cam.projectionMatrixInverse.copy(savedInv);
  view.prevVP.value.copy(vp.multiplyMatrices(unjittered, cam.matrixWorldInverse));
  view.prevToView.value.copy(cam.matrixWorldInverse);
  havePrev = true;
}
/** forget the past, e.g. after a swap of the look */
export function dropHistory(): void { havePrev = false; }
