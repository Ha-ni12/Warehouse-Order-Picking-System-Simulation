// Procedural geometry for the warehouse. Everything is built from Three.js
// primitives at runtime: no downloaded models, textures or fonts.

import * as THREE from "three";
import { CSS2DObject } from "three/examples/jsm/renderers/CSS2DRenderer.js";
import {
  BOX_SIZE,
  COLORS,
  CORRIDOR_Z,
  FLOOR,
  PACK_BENCHES,
  PALLET,
  PALLETS,
  QC_DESK,
  QUEUES,
  queueBounds,
  RACK,
  RACK_X,
  STAGE_TINT,
  ZONES,
} from "./layout";

const mat = (color: THREE.ColorRepresentation, opts: Partial<THREE.MeshStandardMaterialParameters> = {}) =>
  new THREE.MeshStandardMaterial({ color, roughness: 0.85, metalness: 0.02, ...opts });

function box(w: number, h: number, d: number, material: THREE.Material, x = 0, y = 0, z = 0): THREE.Mesh {
  const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), material);
  m.position.set(x, y, z);
  m.castShadow = true;
  m.receiveShadow = true;
  return m;
}

/** Small deterministic PRNG so decorations look the same on every load. */
function mulberry32(seed: number) {
  return () => {
    seed |= 0;
    seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export function makeLabel(className: string, html: string): CSS2DObject {
  const div = document.createElement("div");
  div.className = className;
  div.innerHTML = html;
  return new CSS2DObject(div);
}

// ---- floor, zones, walls ------------------------------------------------------

export function buildFloor(): THREE.Group {
  const g = new THREE.Group();
  const w = FLOOR.maxX - FLOOR.minX;
  const d = FLOOR.maxZ - FLOOR.minZ;
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(w, d), mat(COLORS.floor, { roughness: 0.95 }));
  floor.rotation.x = -Math.PI / 2;
  floor.position.set((FLOOR.minX + FLOOR.maxX) / 2, 0, (FLOOR.minZ + FLOOR.maxZ) / 2);
  floor.receiveShadow = true;
  g.add(floor);

  for (const z of ZONES) {
    const plane = new THREE.Mesh(
      new THREE.PlaneGeometry(z.maxX - z.minX, z.maxZ - z.minZ),
      mat(STAGE_TINT[z.id], { roughness: 1 }),
    );
    plane.rotation.x = -Math.PI / 2;
    plane.position.set((z.minX + z.maxX) / 2, 0.01, (z.minZ + z.maxZ) / 2);
    plane.receiveShadow = true;
    g.add(plane);
    // coloured edge strip at the front of each zone
    const color = z.id === "receiving" ? COLORS.receiving : z.id === "dispatch" ? COLORS.dispatch : COLORS[z.id];
    const strip = new THREE.Mesh(new THREE.PlaneGeometry(z.maxX - z.minX, 0.35), mat(color, { roughness: 1 }));
    strip.rotation.x = -Math.PI / 2;
    strip.position.set((z.minX + z.maxX) / 2, 0.015, z.maxZ - 0.175);
    g.add(strip);
  }

  // Safety lines along the main walkway (decorative but helps read the corridor).
  const lineMat = mat("#e8c547", { roughness: 1 });
  for (const zLine of [CORRIDOR_Z + 1.25, 14.6]) {
    const line = new THREE.Mesh(new THREE.PlaneGeometry(FLOOR.maxX - FLOOR.minX - 4, 0.12), lineMat);
    line.rotation.x = -Math.PI / 2;
    line.position.set(0, 0.02, zLine);
    g.add(line);
  }
  return g;
}

export function buildWalls(): THREE.Group {
  const g = new THREE.Group();
  const wallMat = mat("#eceae4", { roughness: 0.95 });
  const trim = mat("#9a988f");
  const h = 6.5;
  const back = box(FLOOR.maxX - FLOOR.minX, h, 0.4, wallMat, 0, h / 2, FLOOR.minZ - 0.2);
  g.add(back);
  // Side walls with a dock door opening in the middle (z in [-5, 5]).
  for (const x of [FLOOR.minX - 0.2, FLOOR.maxX + 0.2]) {
    const segLen = (FLOOR.maxZ - FLOOR.minZ) / 2 - 5;
    g.add(box(0.4, h, segLen, wallMat, x, h / 2, FLOOR.minZ + segLen / 2));
    g.add(box(0.4, h, segLen, wallMat, x, h / 2, FLOOR.maxZ - segLen / 2));
    g.add(box(0.4, 1.6, 10, wallMat, x, h - 0.8, 0)); // lintel
    g.add(box(0.5, 0.25, 10.4, trim, x, h - 1.6, 0));
  }
  // Skirting along the back wall
  g.add(box(FLOOR.maxX - FLOOR.minX, 0.3, 0.1, trim, 0, 0.15, FLOOR.minZ + 0.05));
  return g;
}

// ---- picking racks ---------------------------------------------------------------

export function buildRacks(): { frame: THREE.Group; stock: THREE.InstancedMesh } {
  const frame = new THREE.Group();
  const upright = mat("#4a5560", { metalness: 0.3, roughness: 0.6 });
  const beam = mat("#8a9aab", { metalness: 0.3, roughness: 0.6 });
  const len = RACK.maxZ - RACK.minZ;
  const midZ = (RACK.minZ + RACK.maxZ) / 2;
  const bays = 6;
  for (const x of RACK_X) {
    for (let b = 0; b <= bays; b++) {
      const z = RACK.minZ + (b * len) / bays;
      for (const dx of [-RACK.depth / 2, RACK.depth / 2]) {
        frame.add(box(0.12, RACK.height, 0.12, upright, x + dx, RACK.height / 2, z));
      }
    }
    for (let l = 0; l < RACK.levels; l++) {
      const y = 0.35 + l * ((RACK.height - 0.4) / (RACK.levels - 1));
      frame.add(box(RACK.depth, 0.08, len, beam, x, y, midZ));
    }
  }

  // Stock boxes on the shelves (one instanced mesh: cheap to draw).
  const rand = mulberry32(331);
  const palette = ["#c49a6c", "#b98d5f", "#d2ad7f", "#a9b4be", "#c7c2b8", "#9fb7a8"].map((c) => new THREE.Color(c));
  const positions: THREE.Matrix4[] = [];
  const colors: THREE.Color[] = [];
  const m = new THREE.Matrix4();
  for (const x of RACK_X) {
    for (let l = 0; l < RACK.levels; l++) {
      const y = 0.35 + l * ((RACK.height - 0.4) / (RACK.levels - 1)) + 0.04;
      for (let z = RACK.minZ + 0.6; z < RACK.maxZ - 0.4; z += 0.85) {
        if (rand() < 0.22) continue;
        const sx = 0.55 + rand() * 0.5;
        const sy = 0.35 + rand() * 0.55;
        const sz = 0.5 + rand() * 0.25;
        m.compose(
          new THREE.Vector3(x + (rand() - 0.5) * 0.2, y + sy / 2, z),
          new THREE.Quaternion(),
          new THREE.Vector3(sx, sy, sz),
        );
        positions.push(m.clone());
        colors.push(palette[Math.floor(rand() * palette.length)]);
      }
    }
  }
  const stock = new THREE.InstancedMesh(new THREE.BoxGeometry(1, 1, 1), mat("#ffffff"), positions.length);
  positions.forEach((p, i) => {
    stock.setMatrixAt(i, p);
    stock.setColorAt(i, colors[i]);
  });
  stock.castShadow = true;
  stock.receiveShadow = true;
  return { frame, stock };
}

// ---- stations --------------------------------------------------------------------

function workTable(width: number, depth: number, trimColor: string): THREE.Group {
  const g = new THREE.Group();
  const top = mat("#b8946a", { roughness: 0.7 });
  const leg = mat("#5b5f66", { metalness: 0.4, roughness: 0.5 });
  g.add(box(width, 0.1, depth, top, 0, 0.92, 0));
  g.add(box(width, 0.14, 0.06, mat(trimColor), 0, 0.84, depth / 2)); // stage-coloured front edge
  for (const sx of [-1, 1]) for (const sz of [-1, 1]) g.add(box(0.08, 0.88, 0.08, leg, (sx * (width - 0.2)) / 2, 0.44, (sz * (depth - 0.2)) / 2));
  g.add(box(width - 0.3, 0.06, depth - 0.3, leg, 0, 0.25, 0)); // lower shelf
  return g;
}

export function buildStations(): THREE.Group {
  const g = new THREE.Group();
  for (const b of PACK_BENCHES) {
    const t = workTable(3.2, 1.3, COLORS.packing);
    t.position.set(b.x, 0, b.z);
    // tape dispenser + flattened cartons for flavour
    t.add(box(0.35, 0.18, 0.2, mat("#3d3d3d"), -1.2, 1.06, -0.35));
    t.add(box(0.9, 0.05, 0.7, mat(COLORS.shipped), 1.0, 0.99, -0.2));
    g.add(t);
  }
  const desk = workTable(2.6, 1.3, COLORS.qc);
  desk.position.set(QC_DESK.x, 0, QC_DESK.z);
  // monitor + scanner
  desk.add(box(0.75, 0.48, 0.05, mat("#24272b"), 0.7, 1.25, -0.4));
  desk.add(box(0.12, 0.25, 0.12, mat("#24272b"), 0.7, 1.0, -0.4));
  desk.add(box(0.18, 0.08, 0.3, mat(COLORS.qc), -0.8, 1.01, -0.3));
  g.add(desk);
  return g;
}

export function buildPallets(): THREE.Group {
  const g = new THREE.Group();
  const wood = mat("#a8865a", { roughness: 0.9 });
  for (const p of PALLETS) {
    g.add(box(PALLET.size, 0.12, PALLET.size, wood, p.x, 0.22, p.z));
    for (const dx of [-0.9, 0, 0.9]) g.add(box(0.22, 0.16, PALLET.size, wood, p.x + dx, 0.08, p.z));
  }
  return g;
}

/** Queue lane guides painted on the floor (one thin outline per queue). */
export function buildQueueGuides(): THREE.Group {
  const g = new THREE.Group();
  for (const station of ["picking", "packing", "qc"] as const) {
    const color = COLORS[station];
    const b = queueBounds(station);
    const shape = new THREE.EdgesGeometry(new THREE.PlaneGeometry(b.maxX - b.minX, b.maxZ - b.minZ));
    const outline = new THREE.LineSegments(shape, new THREE.LineBasicMaterial({ color, transparent: true, opacity: 0.6 }));
    outline.rotation.x = -Math.PI / 2;
    outline.position.set((b.minX + b.maxX) / 2, 0.03, (b.minZ + b.maxZ) / 2);
    g.add(outline);
    // Arrow just past the head of the queue, pointing toward the station it feeds.
    const head = QUEUES[station].head;
    const arrow = new THREE.Mesh(new THREE.ConeGeometry(0.34, 0.85, 3), mat(color));
    arrow.rotation.set(0, 0, -Math.PI / 2);
    arrow.position.set(head.x + 1.0, 0.36, head.z);
    arrow.castShadow = true;
    g.add(arrow);
  }
  return g;
}

function truck(color: string): THREE.Group {
  const g = new THREE.Group();
  g.add(box(9, 3.4, 3.2, mat("#f2f1ec"), 0, 2.2, 0));
  g.add(box(9.02, 0.35, 3.22, mat(color), 0, 1.0, 0));
  const cab = box(2.4, 2.6, 3.0, mat(color), 5.9, 1.8, 0);
  g.add(cab);
  g.add(box(0.05, 0.9, 2.4, mat("#30363d", { metalness: 0.4, roughness: 0.2 }), 7.11, 2.4, 0));
  const wheel = new THREE.CylinderGeometry(0.5, 0.5, 0.4, 16);
  const tyre = mat("#222");
  for (const x of [-3, -2, 5.6]) {
    for (const z of [-1.5, 1.5]) {
      const w = new THREE.Mesh(wheel, tyre);
      w.rotation.x = Math.PI / 2;
      w.position.set(x, 0.5, z);
      g.add(w);
    }
  }
  return g;
}

export function buildDecor(): THREE.Group {
  const g = new THREE.Group();
  const inbound = truck("#6f7b86");
  inbound.position.set(FLOOR.minX - 5.2, 0, 0);
  inbound.rotation.y = Math.PI; // cab facing away from the building
  g.add(inbound);
  const outbound = truck(COLORS.dispatch);
  outbound.position.set(FLOOR.maxX + 5.2, 0, 0);
  g.add(outbound);
  // Ground outside the doors
  const apron = mat("#c3c6c9", { roughness: 1 });
  for (const x of [FLOOR.minX - 7, FLOOR.maxX + 7]) {
    const p = new THREE.Mesh(new THREE.PlaneGeometry(14, 14), apron);
    p.rotation.x = -Math.PI / 2;
    p.position.set(x, -0.01, 0);
    p.receiveShadow = true;
    g.add(p);
  }
  // Inbound crates at receiving
  const crate = mat(COLORS.shipped);
  const rand = mulberry32(7);
  for (let i = 0; i < 10; i++) {
    g.add(box(0.8, 0.6, 0.8, crate, -41.6 + (i % 2) * 0.95, 0.3 + Math.floor(i / 6) * 0.62, -8.5 + (i % 6) * 0.95 + rand() * 0.05));
  }
  return g;
}

// ---- people and carts -----------------------------------------------------------

export interface WorkerFigure {
  group: THREE.Group;
  bodyMat: THREE.MeshStandardMaterial;
  cart?: THREE.Group;
}

export function makeWorker(withCart: boolean): WorkerFigure {
  const group = new THREE.Group();
  const bodyMat = mat(COLORS.idle);
  const body = new THREE.Mesh(new THREE.CapsuleGeometry(0.32, 0.8, 4, 10), bodyMat);
  body.position.y = 0.78;
  body.castShadow = true;
  group.add(body);
  const head = new THREE.Mesh(new THREE.SphereGeometry(0.24, 16, 12), mat(COLORS.skin));
  head.position.y = 1.62;
  head.castShadow = true;
  group.add(head);
  const fig: WorkerFigure = { group, bodyMat };
  if (withCart) {
    const cart = new THREE.Group();
    const frame = mat("#5b5f66", { metalness: 0.5, roughness: 0.4 });
    cart.add(box(0.9, 0.06, 0.9, frame, 0, 0.55, 0));
    cart.add(box(0.9, 0.06, 0.9, frame, 0, 0.2, 0));
    for (const sx of [-1, 1]) cart.add(box(0.05, 0.95, 0.05, frame, sx * 0.42, 0.55, 0.42));
    cart.add(box(0.9, 0.05, 0.05, frame, 0, 1.0, 0.42)); // handle
    cart.position.set(0, 0, -0.95); // in front of the picker
    group.add(cart);
    fig.cart = cart;
  }
  return fig;
}

export const ORDER_GEOMETRY = new THREE.BoxGeometry(BOX_SIZE, BOX_SIZE * 0.78, BOX_SIZE);
