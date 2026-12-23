/** Material set-up shared by all transparent effects. */
import * as THREE from 'three/webgpu';
import { view as lens } from '../../render/view';
import { cameraPosition, cameraProjectionMatrix, cameraWorldMatrix, clamp, dot, float, Fn, length, max, mix, mrt, N, output, screenSize, smoothstep, vec3, vec4 } from './tsl';

export interface FxMaterialOptions { side?: THREE.Side; depthTest?: boolean;
  /** how strongly the bright parts tell the temporal filter to trust the present. High for thin fast things (sparks), low for big soft light */
  react?: number;
  /** multiplies what goes into the bloom */
  bloom?: number }

/** Premultiplied "blend-add": the colour node carries rgb (already multiplied) and coverage. Alpha 0 adds light, alpha 1 covers. Smoke and sparks need no separate blend state. */
export function fxMaterial(name: string, rgba: N, position?: N, o: FxMaterialOptions = {}): THREE.MeshBasicNodeMaterial {
  const m = new THREE.MeshBasicNodeMaterial(); m.name = 'vfx_' + name; m.transparent = true; m.depthWrite = false; m.depthTest = o.depthTest ?? true; m.fog = false; m.side = o.side ?? THREE.DoubleSide; m.forceSinglePass = true; m.toneMapped = false;
  m.blending = THREE.CustomBlending; m.blendEquation = THREE.AddEquation; m.blendSrc = THREE.OneFactor; m.blendDst = THREE.OneMinusSrcAlphaFactor; m.blendSrcAlpha = THREE.OneFactor; m.blendDstAlpha = THREE.OneMinusSrcAlphaFactor;
  m.colorNode = vec4(rgba); if (position) m.positionNode = position;
  // second target of the souls pass: what glows, and in alpha how much the temporal filter should believe this frame
  const gain = o.bloom ?? 1, react = o.react ?? .4; (m as any).mrtNode = mrt({ bloom: Fn(() => { const c = output.toVar(), b = max(max(c.r, c.g), c.b).toVar(); return vec4(c.rgb.mul(smoothstep(.7, 2.2, b)).mul(gain), max(c.a, clamp(b.mul(1.5), 0, 1).mul(react))); })() });
  return m;
}
export const camRight: N = cameraWorldMatrix.element(0).xyz; export const camUp: N = cameraWorldMatrix.element(1).xyz;
/** metres covered by one pixel at a world position */
export const pixelAt = (p: N): N => p.sub(cameraPosition).length().mul(2).div(cameraProjectionMatrix.element(1).y.mul(screenSize.y));
/** 1, and down to `least` for what stands between the lens and the knight. Oswald and his mace thin out in the same place (`lensLine` in render/view.ts): his fire must not close the gap again */
export const beforeKnight = (p: N, least: number): N => {
  const to = lens.knight.sub(cameraPosition).toVar(), q = p.sub(cameraPosition).toVar(), t = dot(q, to).div(dot(to, to)).toVar(), off = length(q.sub(to.mul(t)).mul(vec3(1, .58, 1))).div(max(t, .05));
  const free = max(smoothstep(.45, 1.05, off), smoothstep(.74, .88, t)).toVar(); return mix(float(1), mix(float(least), float(1), free.mul(free)), lens.gap); // squared: many layers of light lie over each other
};
