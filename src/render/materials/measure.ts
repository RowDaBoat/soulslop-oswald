/** Real size of a mesh's texture space and of its geometry units, so that detail has the same grain on every part. */
import * as THREE from 'three/webgpu';

export interface Measure {
  /** texture units per metre in the world. 0 = the mesh has no usable texture coordinates */
  uvPerMetre: number;
  /** authored metres per geometry unit (quantised meshes are not in metres) */
  metres: number;
}

const a = new THREE.Vector3(), b = new THREE.Vector3(), c = new THREE.Vector3(), ga = new THREE.Vector3(), gb = new THREE.Vector3(), s = new THREE.Vector3();

export function measure(m: THREE.Mesh): Measure {
  const g = m.geometry, uv = g.attributes.uv, idx = g.index, p = g.attributes.position;
  const n = (idx ? idx.count : p.count) / 3 | 0;
  let area = 0, uvArea = 0, world = 0, local = 0;
  m.updateWorldMatrix(true, false);
  let top: THREE.Object3D = m;
  while (top.parent && !(top.parent as any).isScene) top = top.parent;
  const scale = top.getWorldScale(s).x || 1;
  // about 400 triangles are plenty for an average
  for (let k = 0, step = Math.max(1, n / 400 | 0); k < n; k += step) {
    const [i, j, l] = [0, 1, 2].map(q => idx ? idx.getX(k * 3 + q) : k * 3 + q);
    m.getVertexPosition(i, a).applyMatrix4(m.matrixWorld);
    m.getVertexPosition(j, b).applyMatrix4(m.matrixWorld);
    m.getVertexPosition(l, c).applyMatrix4(m.matrixWorld);
    world += a.distanceTo(b);
    local += ga.fromBufferAttribute(p, i).distanceTo(gb.fromBufferAttribute(p, j));
    area += b.sub(a).cross(c.sub(a)).length();
    if (uv) uvArea += Math.abs((uv.getX(j) - uv.getX(i)) * (uv.getY(l) - uv.getY(i)) - (uv.getX(l) - uv.getX(i)) * (uv.getY(j) - uv.getY(i)));
  }
  return { uvPerMetre: area > 0 ? Math.sqrt(uvArea / area) : 0, metres: local > 0 ? world / local / scale : 1 };
}
