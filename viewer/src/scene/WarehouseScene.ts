// The Three.js scene. It never decides anything about the simulation: each
// frame it reads the Playback state (queues, worker assignments, departures)
// and moves meshes toward where that state says they belong.

import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { CSS2DObject, CSS2DRenderer } from "three/examples/jsm/renderers/CSS2DRenderer.js";
import type { Playback } from "../trace/playback";
import { STATIONS, type StationId } from "../trace/types";
import {
  buildDecor,
  buildFloor,
  buildPallets,
  buildQueueGuides,
  buildRacks,
  buildStations,
  buildWalls,
  makeLabel,
  makeWorker,
  ORDER_GEOMETRY,
  type WorkerFigure,
} from "./builders";
import {
  BOX_SIZE,
  COLORS,
  CORRIDOR_Z,
  FLOOR_Y,
  PICKER_HOME_Z,
  QUEUES,
  SPAWN,
  WORKER_BEHIND,
  ZONES,
  aisleFor,
  benchFor,
  palletSlot,
  pickerPosition,
  queueSlot,
} from "./layout";

export type CameraPreset = "overview" | "iso" | "top";

interface OrderVis {
  mesh: THREE.Mesh;
  key: string;
  path: THREE.Vector3[];
}

interface WorkerVis {
  id: string;
  station: StationId;
  fig: WorkerFigure;
  aisleX: number;
  spot: THREE.Vector3; // where the order sits while being served (bench/desk)
  label: CSS2DObject;
  textEl: HTMLSpanElement;
  barEl: HTMLSpanElement;
  lastText: string;
}

const SERVICE_Y = 0.97 + (BOX_SIZE * 0.78) / 2;
const CART_TOP_Y = 0.58 + (BOX_SIZE * 0.78) / 2;

/** Mix a hex colour with white in sRGB space (what designers mean by "lighter"). */
function lighten(hex: string, amount: number): THREE.Color {
  const n = parseInt(hex.slice(1), 16);
  const mix = (c: number) => Math.round(c + (255 - c) * amount);
  const r = mix((n >> 16) & 255);
  const g = mix((n >> 8) & 255);
  const b = mix(n & 255);
  return new THREE.Color(`rgb(${r}, ${g}, ${b})`);
}

// Camera presets. The distance is fitted to the viewport so the whole floor is visible.
const PRESETS: Record<CameraPreset, { az: number; el: number; target: THREE.Vector3 }> = {
  overview: { az: 0, el: 56, target: new THREE.Vector3(0, 0, 0.5) },
  iso: { az: 45, el: 35.264, target: new THREE.Vector3(0, 0, 0) },
  top: { az: 0, el: 89.5, target: new THREE.Vector3(0, 0, 0) },
};

export class WarehouseScene {
  readonly renderer: THREE.WebGLRenderer;
  readonly labels: CSS2DRenderer;
  readonly scene = new THREE.Scene();
  readonly camera: THREE.PerspectiveCamera;
  readonly controls: OrbitControls;
  private container: HTMLElement;
  private sun: THREE.DirectionalLight;
  private decor: THREE.Group;
  private stock: THREE.InstancedMesh;
  private dynamic = new THREE.Group();
  private orders = new Map<number, OrderVis>();
  private workers = new Map<string, WorkerVis>();
  private bodyToWorker = new Map<THREE.Object3D, string>();
  private queueLabels = {} as Record<StationId, { obj: CSS2DObject; el: HTMLElement; last: number }>;
  private zoneSubtitles = new Map<string, HTMLElement>();
  private waitingMat = {} as Record<StationId, THREE.MeshStandardMaterial>;
  private serviceMat = {} as Record<StationId, THREE.MeshStandardMaterial>;
  private shippedMat = new THREE.MeshStandardMaterial({ color: COLORS.shipped, roughness: 0.8 });
  private selected: number | null = null;
  private marker: THREE.Group;
  private selectedLabel: CSS2DObject;
  private outline: THREE.Mesh;
  private snapNext = true;
  private raycaster = new THREE.Raycaster();
  private camAnim: { from: THREE.Vector3; to: THREE.Vector3; fromT: THREE.Vector3; toT: THREE.Vector3; t: number } | null = null;
  private time = 0;
  simple = false;
  follow = false;

  constructor(container: HTMLElement, opts: { simple?: boolean } = {}) {
    this.container = container;
    this.simple = !!opts.simple;
    this.renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: "high-performance" });
    this.renderer.setPixelRatio(this.simple ? 1 : Math.min(window.devicePixelRatio, 2));
    this.renderer.shadowMap.enabled = !this.simple;
    this.renderer.shadowMap.type = THREE.PCFShadowMap;
    this.renderer.outputColorSpace = THREE.SRGBColorSpace;
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.05;
    container.appendChild(this.renderer.domElement);

    this.labels = new CSS2DRenderer();
    this.labels.domElement.className = "label-layer";
    container.appendChild(this.labels.domElement);

    this.scene.background = new THREE.Color("#e6ebee");
    this.scene.fog = new THREE.Fog("#e6ebee", 160, 320);

    this.camera = new THREE.PerspectiveCamera(34, 1, 0.5, 900);
    this.controls = new OrbitControls(this.camera, this.renderer.domElement);
    this.controls.enableDamping = true;
    this.controls.dampingFactor = 0.08;
    this.controls.maxPolarAngle = Math.PI / 2 - 0.04;
    this.controls.minDistance = 8;
    this.controls.maxDistance = 320;
    this.controls.addEventListener("start", () => {
      this.activePreset = null; // the user took over the camera
      this.camAnim = null;
    });

    // Lights
    this.scene.add(new THREE.HemisphereLight("#ffffff", "#b9b4a8", 1.35));
    this.sun = new THREE.DirectionalLight("#fff6ea", 1.9);
    this.sun.position.set(-30, 60, 35);
    this.sun.castShadow = !this.simple;
    this.sun.shadow.mapSize.set(2048, 2048);
    const sc = this.sun.shadow.camera;
    sc.left = -55;
    sc.right = 55;
    sc.top = 40;
    sc.bottom = -40;
    sc.near = 10;
    sc.far = 160;
    this.sun.shadow.bias = -0.0005;
    this.scene.add(this.sun);

    // Static warehouse
    this.scene.add(buildFloor(), buildWalls(), buildStations(), buildPallets(), buildQueueGuides());
    const racks = buildRacks();
    this.stock = racks.stock;
    this.scene.add(racks.frame, racks.stock);
    this.decor = buildDecor();
    this.scene.add(this.decor);
    this.decor.visible = !this.simple;
    this.stock.visible = !this.simple;

    for (const s of STATIONS) {
      this.waitingMat[s] = new THREE.MeshStandardMaterial({ color: lighten(COLORS[s], 0.18), roughness: 0.75 });
      this.serviceMat[s] = new THREE.MeshStandardMaterial({
        color: COLORS[s],
        roughness: 0.6,
        emissive: new THREE.Color(COLORS[s]),
        emissiveIntensity: 0.18,
      });
    }

    this.buildSignsAndQueueLabels();

    // Selection marker
    this.marker = new THREE.Group();
    const cone = new THREE.Mesh(
      new THREE.ConeGeometry(0.32, 0.7, 16),
      new THREE.MeshStandardMaterial({ color: "#111111", emissive: "#111111" }),
    );
    cone.rotation.x = Math.PI;
    this.marker.add(cone);
    this.marker.visible = false;
    this.scene.add(this.marker);
    this.outline = new THREE.Mesh(
      ORDER_GEOMETRY,
      new THREE.MeshBasicMaterial({ color: "#111111", side: THREE.BackSide }),
    );
    this.outline.scale.setScalar(1.28);
    this.selectedLabel = makeLabel("label-order", "");
    this.selectedLabel.position.set(0, 1.25, 0);
    this.marker.add(this.selectedLabel);

    this.scene.add(this.dynamic);
    this.resize();
    this.setCamera("overview", true);
  }

  // ---- static labels ----------------------------------------------------------

  private buildSignsAndQueueLabels(): void {
    for (const z of ZONES) {
      const color = z.id === "receiving" ? COLORS.receiving : z.id === "dispatch" ? COLORS.dispatch : COLORS[z.id];
      const label = makeLabel(
        "label-zone",
        `<span class="chip" style="background:${color}"></span><b>${z.title}</b><small></small>`,
      );
      label.position.set((z.minX + z.maxX) / 2, 7.6, z.minZ + 0.5);
      this.scene.add(label);
      this.zoneSubtitles.set(z.id, label.element.querySelector("small") as HTMLElement);
    }
    for (const s of STATIONS) {
      const q = QUEUES[s];
      const label = makeLabel("label-queue", "");
      // In front of the line (toward the camera) so it never hides the head of the queue.
      label.position.set(q.head.x - 1.2, 0.05, q.head.z + 2.3);
      this.scene.add(label);
      this.queueLabels[s] = { obj: label, el: label.element, last: -1 };
    }
  }

  // ---- trace-specific objects -------------------------------------------------

  loadTrace(pb: Playback): void {
    // Clear old dynamic objects and their labels.
    for (const w of this.workers.values()) w.label.removeFromParent();
    this.dynamic.clear();
    this.orders.clear();
    this.workers.clear();
    this.bodyToWorker.clear();
    this.setSelected(null);

    const sc = pb.doc.scenario;
    const sub: Record<string, string> = {
      receiving: `Exp(mean ${sc.mean_interarrival_min} min) · ${sc.arrival_rate_per_hour.toFixed(0)} orders/h`,
      picking: `${sc.pickers} pickers · Normal(${sc.pick_mean_min}, ${sc.pick_sd_min}) min`,
      packing: `${sc.packers} packers · Uniform(${sc.pack_min_min}, ${sc.pack_max_min}) min`,
      qc: `${sc.qc_inspectors} inspector · ${sc.qc_time_min} min each`,
      dispatch: "completed orders",
    };
    for (const [id, el] of this.zoneSubtitles) el.textContent = sub[id] ?? "";

    for (const s of STATIONS) {
      pb.workers[s].forEach((id, i) => {
        const fig = makeWorker(s === "picking");
        let aisleX = 0;
        const spot = new THREE.Vector3();
        if (s === "picking") {
          aisleX = aisleFor(i, pb.workers.picking.length);
          fig.group.position.set(aisleX, 0, PICKER_HOME_Z);
        } else {
          const b = benchFor(s, i);
          fig.group.position.set(b.x, 0, b.z - WORKER_BEHIND);
          fig.group.rotation.y = Math.PI; // face the bench / camera
          spot.set(b.x - (s === "qc" ? 0.3 : 0), SERVICE_Y, b.z + 0.05);
        }
        const el = document.createElement("div");
        el.className = "label-worker";
        el.innerHTML = `<span class="w-text"></span><span class="w-bar"><span></span></span>`;
        const label = new CSS2DObject(el);
        label.position.set(0, 2.35, 0);
        fig.group.add(label);
        this.dynamic.add(fig.group);
        fig.group.traverse((o) => {
          if ((o as THREE.Mesh).isMesh) this.bodyToWorker.set(o, id);
        });
        this.workers.set(id, {
          id,
          station: s,
          fig,
          aisleX,
          spot,
          label,
          textEl: el.querySelector(".w-text") as HTMLSpanElement,
          barEl: el.querySelector(".w-bar > span") as HTMLSpanElement,
          lastText: "",
        });
      });
    }

    for (const id of pb.orderIds) {
      const mesh = new THREE.Mesh(ORDER_GEOMETRY, this.waitingMat.picking);
      mesh.castShadow = true;
      mesh.visible = false;
      mesh.userData.orderId = id;
      mesh.position.set(SPAWN.x, FLOOR_Y, SPAWN.z);
      this.dynamic.add(mesh);
      this.orders.set(id, { mesh, key: "", path: [] });
    }
    for (const s of STATIONS) this.queueLabels[s].last = -1;
    this.snapNext = true;
  }

  /** Teleport everything to its target on the next frame (after seeks and restarts). */
  requestSnap(): void {
    this.snapNext = true;
  }

  // ---- per-frame update --------------------------------------------------------

  update(pb: Playback, dt: number, speed: number): void {
    this.time += dt;
    const snap = this.snapNext;
    this.snapNext = false;

    // Workers: position (pickers walk their aisle as the pick progresses), colour, label.
    for (const w of this.workers.values()) {
      const orderId = pb.assignment.get(w.id) ?? null;
      const busy = orderId != null;
      w.fig.bodyMat.color.set(busy ? COLORS[w.station] : COLORS.idle);
      const progress = busy ? pb.serviceProgress(orderId, w.station) : 0;
      if (w.station === "picking") {
        const p = pickerPosition(w.aisleX, progress);
        w.fig.group.position.set(p.x, 0, p.z);
        w.fig.group.rotation.y = busy && progress >= 0.5 ? Math.PI : 0;
      }
      const text = busy ? `${w.id} · #${orderId}` : `${w.id} · idle`;
      if (text !== w.lastText) {
        w.textEl.textContent = text;
        w.label.element.classList.toggle("busy", busy);
        w.label.element.style.setProperty("--stage", COLORS[w.station]);
        w.lastText = text;
      }
      w.barEl.style.width = `${(progress * 100).toFixed(1)}%`;
    }

    // Queue counters
    for (const s of STATIONS) {
      const n = pb.queues[s].length;
      const ql = this.queueLabels[s];
      if (n !== ql.last) {
        ql.el.innerHTML = `<span class="chip" style="background:${COLORS[s]}"></span>${s === "qc" ? "QC" : s[0].toUpperCase() + s.slice(1)} queue <b>${n}</b>`;
        ql.last = n;
      }
    }

    // Orders
    const rankInQueue = new Map<number, [StationId, number]>();
    for (const s of STATIONS) pb.queues[s].forEach((id, k) => rankInQueue.set(id, [s, k]));
    const departRank = new Map<number, number>();
    pb.departed.forEach((id, k) => departRank.set(id, k));

    const v = 26 * Math.max(1, Math.sqrt(speed / 2));
    const tmp = new THREE.Vector3();
    for (const [id, vis] of this.orders) {
      const st = pb.status.get(id)!;
      let key: string;
      let mat: THREE.Material;
      const target = tmp;
      if (st.kind === "pending") {
        if (vis.mesh.visible) {
          vis.mesh.visible = false;
          vis.mesh.position.set(SPAWN.x, FLOOR_Y, SPAWN.z);
        }
        vis.key = "";
        vis.path = [];
        continue;
      } else if (st.kind === "queued") {
        const [s, k] = rankInQueue.get(id) ?? [st.station, 0];
        const p = queueSlot(s, k);
        target.set(p.x, p.y, p.z);
        key = `q:${s}`;
        mat = this.waitingMat[s];
      } else if (st.kind === "service" || st.kind === "handoff") {
        const w = this.workers.get(st.worker)!;
        if (st.station === "picking") {
          w.fig.cart!.getWorldPosition(target);
          target.y = CART_TOP_Y;
        } else {
          target.copy(w.spot);
        }
        key = `${st.kind === "service" ? "s" : "h"}:${st.worker}`;
        mat = this.serviceMat[st.station];
      } else {
        const p = palletSlot(departRank.get(id) ?? 0);
        target.set(p.x, p.y, p.z);
        key = "d";
        mat = this.shippedMat;
      }

      const mesh = vis.mesh;
      if (mesh.material !== mat) mesh.material = mat;
      if (!mesh.visible) {
        mesh.visible = true;
        mesh.position.set(SPAWN.x, FLOOR_Y, SPAWN.z);
        vis.path = [];
      }
      if (snap) {
        mesh.position.copy(target);
        vis.path = [];
        vis.key = key;
        continue;
      }
      if (key !== vis.key) {
        const fromPicking = vis.key.startsWith("s:PICK") || vis.key.startsWith("h:PICK");
        vis.path = [];
        if (fromPicking && key === "q:packing") {
          // Use the walkway in front of the racks instead of walking through them.
          vis.path.push(new THREE.Vector3(mesh.position.x, FLOOR_Y, CORRIDOR_Z));
          vis.path.push(new THREE.Vector3(target.x, FLOOR_Y, CORRIDOR_Z));
        }
        vis.path.push(target.clone());
        vis.key = key;
      } else if (vis.path.length === 0) {
        if (mesh.position.distanceToSquared(target) > 1e-6) vis.path.push(target.clone());
      } else {
        vis.path[vis.path.length - 1].copy(target);
      }
      // Move along the path at a display speed (no simulated time involved).
      let budget = v * dt;
      while (budget > 0 && vis.path.length) {
        const wp = vis.path[0];
        const d = mesh.position.distanceTo(wp);
        if (d <= budget) {
          mesh.position.copy(wp);
          budget -= d;
          vis.path.shift();
        } else {
          mesh.position.lerp(wp, budget / d);
          budget = 0;
        }
      }
    }

    // Selection marker follows the selected order.
    if (this.selected != null) {
      const vis = this.orders.get(this.selected);
      if (vis && vis.mesh.visible) {
        this.marker.visible = true;
        this.marker.position.copy(vis.mesh.position);
        this.marker.position.y += 1.1 + Math.sin(this.time * 4) * 0.12;
        if (this.follow) {
          const delta = vis.mesh.position.clone().sub(this.controls.target).multiplyScalar(Math.min(1, dt * 3));
          delta.y = 0;
          this.controls.target.add(delta);
          this.camera.position.add(delta);
        }
      } else {
        this.marker.visible = false;
      }
    }

    // Camera preset animation
    if (this.camAnim) {
      const a = this.camAnim;
      a.t = Math.min(1, a.t + dt / 0.7);
      const e = a.t < 0.5 ? 2 * a.t * a.t : 1 - Math.pow(-2 * a.t + 2, 2) / 2;
      this.camera.position.lerpVectors(a.from, a.to, e);
      this.controls.target.lerpVectors(a.fromT, a.toT, e);
      if (a.t >= 1) this.camAnim = null;
    }
    this.controls.update();
  }

  render(): void {
    this.renderer.render(this.scene, this.camera);
    this.labels.render(this.scene, this.camera);
  }

  resize(): void {
    const w = Math.max(1, this.container.clientWidth);
    const h = Math.max(1, this.container.clientHeight);
    this.renderer.setSize(w, h);
    this.labels.setSize(w, h);
    this.camera.aspect = w / h;
    this.camera.updateProjectionMatrix();
    // Keep the whole floor in view while the user has not moved the camera.
    if (this.activePreset && !this.camAnim) this.setCamera(this.activePreset, true);
  }

  // ---- interaction ----------------------------------------------------------------

  /** Order under the pointer (clicking a busy worker selects the order it serves). */
  pick(clientX: number, clientY: number, pb: Playback): number | null {
    const rect = this.renderer.domElement.getBoundingClientRect();
    const ndc = new THREE.Vector2(((clientX - rect.left) / rect.width) * 2 - 1, -((clientY - rect.top) / rect.height) * 2 + 1);
    this.raycaster.setFromCamera(ndc, this.camera);
    const candidates: THREE.Object3D[] = [];
    for (const v of this.orders.values()) if (v.mesh.visible) candidates.push(v.mesh);
    for (const w of this.workers.values()) candidates.push(w.fig.group);
    const hit = this.raycaster.intersectObjects(candidates, true)[0];
    if (!hit) return null;
    if (hit.object.userData.orderId != null) return hit.object.userData.orderId as number;
    const wid = this.bodyToWorker.get(hit.object);
    return wid ? (pb.assignment.get(wid) ?? null) : null;
  }

  setSelected(id: number | null): void {
    this.outline.removeFromParent();
    this.selected = id;
    if (id == null) {
      this.marker.visible = false;
      return;
    }
    const vis = this.orders.get(id);
    if (!vis) return;
    vis.mesh.add(this.outline);
    this.selectedLabel.element.textContent = `#${id}`;
  }

  setSimple(on: boolean): void {
    this.simple = on;
    this.renderer.setPixelRatio(on ? 1 : Math.min(window.devicePixelRatio, 2));
    this.renderer.shadowMap.enabled = !on;
    this.sun.castShadow = !on;
    this.decor.visible = !on;
    this.stock.visible = !on;
    this.scene.traverse((o) => {
      const m = (o as THREE.Mesh).material as THREE.Material | undefined;
      if (m) m.needsUpdate = true;
    });
    this.resize();
  }

  /** Distance at which the floor (plus a margin) fits the current viewport. */
  private fitDistance(az: number, el: number): number {
    const vHalf = THREE.MathUtils.degToRad(this.camera.fov / 2);
    const hHalf = Math.atan(Math.tan(vHalf) * this.camera.aspect);
    const halfW = 45;
    const halfD = 23;
    // Half-extents of the floor seen from this direction (rotated by azimuth, foreshortened by elevation).
    const across = Math.abs(halfW * Math.cos(az)) + Math.abs(halfD * Math.sin(az));
    const deep = (Math.abs(halfW * Math.sin(az)) + Math.abs(halfD * Math.cos(az))) * Math.sin(el) + 6 * Math.cos(el);
    return Math.max(across / Math.tan(hHalf), deep / Math.tan(vHalf)) * 1.04;
  }

  private activePreset: CameraPreset | null = "overview";

  setCamera(preset: CameraPreset, immediate = false): void {
    const p = PRESETS[preset];
    const az = THREE.MathUtils.degToRad(p.az);
    const el = THREE.MathUtils.degToRad(p.el);
    const r = this.fitDistance(az, el);
    this.activePreset = preset;
    const to = new THREE.Vector3(
      p.target.x + r * Math.cos(el) * Math.sin(az),
      p.target.y + r * Math.sin(el),
      p.target.z + r * Math.cos(el) * Math.cos(az),
    );
    if (immediate) {
      this.camera.position.copy(to);
      this.controls.target.copy(p.target);
      this.controls.update();
      return;
    }
    this.follow = false;
    this.camAnim = {
      from: this.camera.position.clone(),
      to,
      fromT: this.controls.target.clone(),
      toT: p.target.clone(),
      t: 0,
    };
  }

  dispose(): void {
    this.controls.dispose();
    this.renderer.dispose();
    this.renderer.domElement.remove();
    this.labels.domElement.remove();
  }
}
