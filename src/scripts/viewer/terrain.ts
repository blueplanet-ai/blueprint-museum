import * as THREE from 'three';

const CELLS = 96; // along each side of the map

/**
 * The height of hills under a point, for the camera to stay above. The hills have tens of thousands of
 * triangles, too many to go through on every frame, so they are sorted once into the squares of a map.
 * They must stand still.
 */
export function createTerrain(meshes: THREE.Mesh[]) {
  const points: number[] = []; // nine numbers a triangle: its three corners in the scene
  const squares = new Map<number, number[]>();
  const box = new THREE.Box3();
  for (const m of meshes) {
    m.updateWorldMatrix(true, false);
    box.expandByObject(m);
  }
  const size = box.getSize(new THREE.Vector3());
  const column = (x: number) => THREE.MathUtils.clamp(Math.floor(((x - box.min.x) / size.x) * CELLS), 0, CELLS - 1);
  const row = (z: number) => THREE.MathUtils.clamp(Math.floor(((z - box.min.z) / size.z) * CELLS), 0, CELLS - 1);

  const corners = [new THREE.Vector3(), new THREE.Vector3(), new THREE.Vector3()];
  for (const m of meshes) {
    const { index, attributes } = m.geometry;
    const count = index ? index.count : attributes.position.count;
    for (let i = 0; i < count; i += 3) {
      corners.forEach((c, j) => c.fromBufferAttribute(attributes.position, index ? index.getX(i + j) : i + j).applyMatrix4(m.matrixWorld));
      const [a, b, c] = corners;
      const at = points.length;
      points.push(a.x, a.y, a.z, b.x, b.y, b.z, c.x, c.y, c.z);
      for (let r = row(Math.min(a.z, b.z, c.z)); r <= row(Math.max(a.z, b.z, c.z)); r++) {
        for (let q = column(Math.min(a.x, b.x, c.x)); q <= column(Math.max(a.x, b.x, c.x)); q++) {
          const key = r * CELLS + q;
          if (!squares.has(key)) squares.set(key, []);
          squares.get(key)!.push(at);
        }
      }
    }
  }

  /** The height of the highest surface at this point, or -Infinity off the map. */
  return (x: number, z: number) => {
    let top = -Infinity;
    if (x < box.min.x || x > box.max.x || z < box.min.z || z > box.max.z) return top;
    for (const i of squares.get(row(z) * CELLS + column(x)) ?? []) {
      const [ax, ay, az, bx, by, bz, cx, cy, cz] = points.slice(i, i + 9);
      const area = (bz - cz) * (ax - cx) + (cx - bx) * (az - cz);
      if (!area) continue; // upright, seen edge-on from above
      const u = ((bz - cz) * (x - cx) + (cx - bx) * (z - cz)) / area;
      const v = ((cz - az) * (x - cx) + (ax - cx) * (z - cz)) / area;
      if (u >= 0 && v >= 0 && u + v <= 1) top = Math.max(top, u * ay + v * by + (1 - u - v) * cy);
    }
    return top;
  };
}
