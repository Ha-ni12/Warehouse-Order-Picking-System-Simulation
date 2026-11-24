// Floor plan of the warehouse (units are metres-ish; x grows left -> right
// along the order route, z grows toward the default camera).
//
//   receiving | picking queue | rack aisles | packing queue + benches | QC queue + desk | dispatch
//
// All positions here are purely visual. Moving between stations takes ZERO
// simulated time; animations only smooth the jump between two trace states.

import type { StationId } from "../trace/types";

export type Vec2 = { x: number; z: number };

export const COLORS = {
  receiving: "#8f8d86",
  picking: "#1baf7a",
  packing: "#6250d6",
  qc: "#eb6834",
  dispatch: "#2a78d6",
  floor: "#dcdad3",
  walkway: "#cfcdc5",
  idle: "#c9c7c0",
  skin: "#e9c7a6",
  shipped: "#c49a6c",
} as const;

export const STAGE_TINT: Record<StationId | "receiving" | "dispatch", string> = {
  receiving: "#e7e6e1",
  picking: "#e2f1eb",
  packing: "#e9e7f6",
  qc: "#f8e9e2",
  dispatch: "#e2eaf4",
};

export const FLOOR = { minX: -43, maxX: 43, minZ: -22, maxZ: 22 };

// ---- zones (floor rectangles with a tint and a sign) -------------------------

export interface Zone {
  id: StationId | "receiving" | "dispatch";
  title: string;
  minX: number;
  maxX: number;
  minZ: number;
  maxZ: number;
}

export const ZONES: Zone[] = [
  { id: "receiving", title: "RECEIVING", minX: -42.5, maxX: -35, minZ: -10, maxZ: 10 },
  { id: "picking", title: "PICKING", minX: -33, maxX: 5, minZ: -19, maxZ: 13.5 },
  { id: "packing", title: "PACKING", minX: 5.6, maxX: 18, minZ: -14, maxZ: 13.5 },
  { id: "qc", title: "QC", minX: 18.6, maxX: 28, minZ: -12, maxZ: 13.5 },
  { id: "dispatch", title: "DISPATCH", minX: 28.6, maxX: 42.5, minZ: -16, maxZ: 16 },
];

// Main walkway in front of the racks, used as a corridor for moving orders.
export const CORRIDOR_Z = 12.2;

export const SPAWN: Vec2 = { x: -39.5, z: 0 }; // inbound dock door
export const EXIT: Vec2 = { x: 41.5, z: 0 }; // outbound dock door

// ---- picking racks and aisles -------------------------------------------------

export const RACK = { depth: 1.3, height: 4.6, minZ: -17.5, maxZ: 6.5, levels: 4 };
export const RACK_X = [-19.5, -15, -10.5, -6, -1.5, 3];
export const AISLE_X = RACK_X.slice(0, -1).map((x, i) => (x + RACK_X[i + 1]) / 2);
export const PICKER_HOME_Z = 9.2;
export const PICK_WALK_DEPTH = 22; // how far a picker walks into the aisle at mid-pick

/** Aisle used by picker i (0-based); pickers are centred among the five aisles. */
export function aisleFor(i: number, pickers: number): number {
  const offset = Math.floor((AISLE_X.length - pickers) / 2);
  return AISLE_X[Math.min(AISLE_X.length - 1, i + Math.max(0, offset))];
}

/** Picker position along its aisle: out and back over the pick (from trace progress 0..1). */
export function pickerPosition(aisleX: number, progress: number): Vec2 {
  const depth = (PICK_WALK_DEPTH * (1 - Math.cos(2 * Math.PI * progress))) / 2;
  return { x: aisleX, z: PICKER_HOME_Z - depth };
}

// ---- packing benches and QC desk --------------------------------------------

export const PACK_BENCHES: Vec2[] = [
  { x: 15, z: -4.5 },
  { x: 15, z: 4.5 },
];
export const QC_DESK: Vec2 = { x: 24.8, z: 0 };
export const WORKER_BEHIND = 1.45; // workers stand behind their bench (toward -z)

export function benchFor(station: StationId, i: number): Vec2 {
  if (station === "packing") return PACK_BENCHES[Math.min(i, PACK_BENCHES.length - 1)];
  // Extra QC inspectors (not in the assignment) would line up along z.
  return { x: QC_DESK.x, z: QC_DESK.z + i * 5 };
}

// ---- FIFO queues ---------------------------------------------------------------
// A queue is a snake of lanes. Slot 0 (the head) is at the front of lane 0,
// next to the station it feeds. Lanes run along z and step away from the station.

export interface QueueSpec {
  head: Vec2;
  laneDir: Vec2; // direction along a lane, away from the head
  laneStep: Vec2; // direction to the next lane
  slotsPerLane: number;
  lanes: number;
  spacing: number;
}

export const QUEUES: Record<StationId, QueueSpec> = {
  // Rows run right-to-left away from the station; the snake then steps toward the back wall.
  picking: {
    head: { x: -22.2, z: 10.6 },
    laneDir: { x: -1, z: 0 },
    laneStep: { x: 0, z: -1 },
    slotsPerLane: 12,
    lanes: 27,
    spacing: 1.0,
  },
  packing: {
    head: { x: 11.6, z: 10.6 },
    laneDir: { x: -1, z: 0 },
    laneStep: { x: 0, z: -1 },
    slotsPerLane: 6,
    lanes: 23,
    spacing: 1.0,
  },
  qc: {
    head: { x: 21.8, z: 10.6 },
    laneDir: { x: -1, z: 0 },
    laneStep: { x: 0, z: -1 },
    slotsPerLane: 3,
    lanes: 21,
    spacing: 1.0,
  },
};

/** Floor rectangle covered by the first layer of a queue (for the painted guide). */
export function queueBounds(station: StationId): { minX: number; maxX: number; minZ: number; maxZ: number } {
  const q = QUEUES[station];
  const pts = [0, q.slotsPerLane - 1, q.slotsPerLane * q.lanes - 1, q.slotsPerLane * (q.lanes - 1)].map((k) => queueSlot(station, k));
  const h = q.spacing / 2;
  return {
    minX: Math.min(...pts.map((p) => p.x)) - h,
    maxX: Math.max(...pts.map((p) => p.x)) + h,
    minZ: Math.min(...pts.map((p) => p.z)) - h,
    maxZ: Math.max(...pts.map((p) => p.z)) + h,
  };
}

export const BOX_SIZE = 0.74;
export const FLOOR_Y = (BOX_SIZE * 0.78) / 2;

/** World position of queue slot k. Overflow beyond the floor area stacks upward. */
export function queueSlot(station: StationId, k: number): { x: number; y: number; z: number } {
  const q = QUEUES[station];
  const perLayer = q.slotsPerLane * q.lanes;
  const layer = Math.floor(k / perLayer);
  const r = k % perLayer;
  const lane = Math.floor(r / q.slotsPerLane);
  const idx = r % q.slotsPerLane;
  const along = lane % 2 === 0 ? idx : q.slotsPerLane - 1 - idx;
  return {
    x: q.head.x + q.laneDir.x * along * q.spacing + q.laneStep.x * lane * q.spacing,
    y: FLOOR_Y + layer * (BOX_SIZE * 0.78 + 0.04),
    z: q.head.z + q.laneDir.z * along * q.spacing + q.laneStep.z * lane * q.spacing,
  };
}

// ---- dispatch pallets ------------------------------------------------------------

export const PALLET = { size: 2.55, perLayer: 9, layers: 3 };
const PALLET_COLS = [31.2, 34.4, 37.6];
const PALLET_ROWS = [-12.5, -8.3, -4.1, 0.1, 4.3, 8.5, 12.7];
export const PALLETS: Vec2[] = PALLET_ROWS.flatMap((z) => PALLET_COLS.map((x) => ({ x, z })));

/** Where the k-th departed order is stacked. */
export function palletSlot(k: number): { x: number; y: number; z: number } {
  const per = PALLET.perLayer * PALLET.layers;
  const p = PALLETS[Math.floor(k / per) % PALLETS.length];
  const extraLayers = Math.floor(k / (per * PALLETS.length)) * PALLET.layers;
  const r = k % per;
  const layer = Math.floor(r / PALLET.perLayer) + extraLayers;
  const cell = r % PALLET.perLayer;
  const cx = (cell % 3) - 1;
  const cz = Math.floor(cell / 3) - 1;
  return { x: p.x + cx * 0.8, y: 0.3 + FLOOR_Y + layer * (BOX_SIZE * 0.78 + 0.02), z: p.z + cz * 0.8 };
}
