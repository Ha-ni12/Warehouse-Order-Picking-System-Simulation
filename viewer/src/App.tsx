import { useCallback, useEffect, useRef, useState } from "react";
import { EventFeed } from "./components/EventFeed";
import { OrderInspector } from "./components/OrderInspector";
import { PlaybackBar, SPEEDS } from "./components/PlaybackBar";
import { ConfigCard, ScenarioPicker } from "./components/ScenarioPanel";
import { StatusPanel } from "./components/StatusPanel";
import { COLORS } from "./scene/layout";
import { type CameraPreset, WarehouseScene } from "./scene/WarehouseScene";
import { fetchIndex, fetchTrace } from "./trace/load";
import { Playback } from "./trace/playback";
import { STATIONS, type TraceDocument, type TraceIndex } from "./trace/types";

// URL options, e.g. ?scenario=p3_ia2&order=17&t=60&speed=5&simple=1&play=1&panels=0
const params = new URLSearchParams(window.location.search);
const initialSpeed = SPEEDS.includes(Number(params.get("speed"))) ? Number(params.get("speed")) : 2;
const initialSimple = params.has("simple") ? params.get("simple") === "1" : localStorage.getItem("wh-simple") === "1";

export default function App() {
  const containerRef = useRef<HTMLDivElement>(null);
  const sceneRef = useRef<WarehouseScene | null>(null);
  const pbRef = useRef<Playback | null>(null);
  const playingRef = useRef(params.get("play") === "1");
  const speedRef = useRef(initialSpeed);
  const simpleRef = useRef(initialSimple);

  const [index, setIndex] = useState<TraceIndex | null>(null);
  const [scenarioId, setScenarioId] = useState<string | null>(params.get("scenario"));
  const [doc, setDoc] = useState<TraceDocument | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [playing, setPlayingState] = useState(playingRef.current);
  const [speed, setSpeedState] = useState(initialSpeed);
  const [selected, setSelectedState] = useState<number | null>(params.has("order") ? Number(params.get("order")) : null);
  const [follow, setFollow] = useState(false);
  const [simple, setSimple] = useState(initialSimple);
  const [panels, setPanels] = useState(params.get("panels") !== "0");
  const [help, setHelp] = useState(false);
  const [, setTick] = useState(0);
  const rerender = useCallback(() => setTick((t) => t + 1), []);

  const setPlaying = useCallback((on: boolean) => {
    playingRef.current = on;
    setPlayingState(on);
  }, []);

  // ---- 3D scene lifecycle + animation loop -----------------------------------
  useEffect(() => {
    const el = containerRef.current!;
    const scene = new WarehouseScene(el, { simple: simpleRef.current });
    sceneRef.current = scene;
    const ro = new ResizeObserver(() => scene.resize());
    ro.observe(el);

    let down: { x: number; y: number } | null = null;
    const onDown = (e: PointerEvent) => (down = { x: e.clientX, y: e.clientY });
    const onUp = (e: PointerEvent) => {
      if (!down || !pbRef.current) return;
      const moved = Math.hypot(e.clientX - down.x, e.clientY - down.y);
      down = null;
      if (moved > 5) return; // that was an orbit drag, not a click
      const id = scene.pick(e.clientX, e.clientY, pbRef.current);
      if (id != null) {
        setSelectedState(id);
      }
    };
    scene.renderer.domElement.addEventListener("pointerdown", onDown);
    scene.renderer.domElement.addEventListener("pointerup", onUp);

    let raf = 0;
    let last = performance.now();
    let lastUi = 0;
    const loop = (now: number) => {
      raf = requestAnimationFrame(loop);
      const pb = pbRef.current;
      if (simpleRef.current && now - last < 32) return; // ~30 fps cap in simple mode
      const dt = Math.min(0.1, (now - last) / 1000);
      last = now;
      if (pb && playingRef.current) {
        pb.advanceTo(pb.clock + dt * speedRef.current);
        if (pb.done) setPlaying(false);
      }
      if (pb) scene.update(pb, dt, speedRef.current);
      scene.render();
      if (now - lastUi > 100) {
        lastUi = now;
        rerender();
      }
    };
    raf = requestAnimationFrame(loop);
    // Read-only hook for automated browser checks (see docs/verification.md).
    (window as unknown as { __warehouseViewer?: unknown }).__warehouseViewer = {
      get playback() {
        return pbRef.current;
      },
      get scene() {
        return sceneRef.current;
      },
    };
    return () => {
      cancelAnimationFrame(raf);
      ro.disconnect();
      scene.dispose();
      sceneRef.current = null;
    };
  }, [rerender, setPlaying]);

  // ---- load the index, then the selected trace ------------------------------------
  useEffect(() => {
    fetchIndex()
      .then((idx) => {
        setIndex(idx);
        setScenarioId((cur) => (cur && idx.traces.some((t) => t.scenario_id === cur) ? cur : idx.default_scenario));
      })
      .catch((e) => setError(String(e)));
  }, []);

  const firstLoad = useRef(true);
  useEffect(() => {
    if (!index || !scenarioId) return;
    const entry = index.traces.find((t) => t.scenario_id === scenarioId);
    if (!entry) return;
    let cancelled = false;
    fetchTrace(entry.file)
      .then((d) => {
        if (cancelled) return;
        const previous = pbRef.current;
        const pb = new Playback(d);
        // Keep the same clock when switching scenarios so they can be compared at the same moment.
        const t = firstLoad.current ? Number(params.get("t") ?? 0) : (previous?.clock ?? 0);
        firstLoad.current = false;
        if (t > 0) pb.seekTime(Math.min(t, pb.endTime));
        pbRef.current = pb;
        sceneRef.current?.loadTrace(pb);
        setSelectedState((sel) => (sel != null && pb.orders.has(sel) ? sel : null));
        setDoc(d);
        const url = new URL(window.location.href);
        url.searchParams.set("scenario", scenarioId);
        window.history.replaceState(null, "", url);
      })
      .catch((e) => setError(String(e)));
    return () => {
      cancelled = true;
    };
  }, [index, scenarioId]);

  // ---- keep the scene in sync with UI state -------------------------------------------
  useEffect(() => {
    sceneRef.current?.setSelected(selected);
    if (selected == null) setFollow(false);
  }, [selected, doc]);
  useEffect(() => {
    if (sceneRef.current) sceneRef.current.follow = follow;
  }, [follow]);
  useEffect(() => {
    simpleRef.current = simple;
    sceneRef.current?.setSimple(simple);
    localStorage.setItem("wh-simple", simple ? "1" : "0");
  }, [simple]);

  // ---- playback actions ---------------------------------------------------------------
  const pb = pbRef.current;
  const afterJump = useCallback(() => {
    sceneRef.current?.requestSnap();
    rerender();
  }, [rerender]);

  const actions = {
    playPause: () => {
      const p = pbRef.current;
      if (!p) return;
      if (!playingRef.current && p.done) {
        p.reset();
        afterJump();
      }
      setPlaying(!playingRef.current);
    },
    restart: () => {
      pbRef.current?.reset();
      setPlaying(false);
      afterJump();
    },
    step: () => {
      setPlaying(false);
      pbRef.current?.stepForward();
      rerender();
    },
    stepBack: () => {
      setPlaying(false);
      pbRef.current?.stepBack();
      afterJump();
    },
    seek: (t: number) => {
      pbRef.current?.seekTime(t);
      afterJump();
    },
    speed: (s: number) => {
      speedRef.current = s;
      setSpeedState(s);
    },
    camera: (p: CameraPreset) => sceneRef.current?.setCamera(p),
    jumpToOrderEvent: () => {
      const p = pbRef.current;
      if (!p || selected == null) return;
      const o = p.orders.get(selected);
      if (!o) return;
      const seqs = [...STATIONS.flatMap((s) => [o.stages[s].arriveSeq, o.stages[s].startSeq, o.stages[s].endSeq]), o.departSeq];
      const next = seqs.find((seq) => seq != null && seq >= p.cursor);
      if (next == null) return;
      setPlaying(false);
      while (p.cursor <= next) p.stepForward();
      rerender();
    },
  };
  const actionsRef = useRef(actions);
  actionsRef.current = actions;

  // ---- keyboard shortcuts --------------------------------------------------------------
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const tag = (e.target as HTMLElement)?.tagName;
      if (tag === "INPUT" || tag === "SELECT" || tag === "TEXTAREA") return;
      const a = actionsRef.current;
      switch (e.key) {
        case " ":
          e.preventDefault();
          a.playPause();
          break;
        case "ArrowRight":
          e.preventDefault();
          a.step();
          break;
        case "ArrowLeft":
          e.preventDefault();
          a.stepBack();
          break;
        case "r":
        case "R":
          a.restart();
          break;
        case "1":
          a.camera("overview");
          break;
        case "2":
          a.camera("iso");
          break;
        case "3":
          a.camera("top");
          break;
        case "f":
        case "F":
          setFollow((f) => !f);
          break;
        case "h":
        case "H":
          setPanels((p) => !p);
          break;
        case "Escape":
          setSelectedState(null);
          setHelp(false);
          break;
        case "?":
          setHelp((h) => !h);
          break;
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  return (
    <div className={`app ${panels ? "" : "panels-hidden"}`}>
      <div className="viewport" ref={containerRef} />

      <header className="topbar panel">
        <div className="title">
          <h1>Warehouse Order Picking</h1>
          <p>
            SimPy trace replay · arrival → <b style={{ color: COLORS.picking }}>picking</b> →{" "}
            <b style={{ color: COLORS.packing }}>packing</b> → <b style={{ color: COLORS.qc }}>QC</b> → departure
          </p>
        </div>
        {index && <ScenarioPicker index={index} current={scenarioId ?? ""} onSelect={setScenarioId} />}
        <div className="toolbar" role="toolbar" aria-label="View options">
          <div className="seg" role="group" aria-label="Camera">
            <button onClick={() => actions.camera("overview")} title="Overview (1)">
              Overview
            </button>
            <button onClick={() => actions.camera("iso")} title="Isometric (2)">
              Isometric
            </button>
            <button onClick={() => actions.camera("top")} title="Top view (3)">
              Top
            </button>
            <button onClick={() => actions.camera("overview")} title="Reset camera to the overview">
              Reset
            </button>
          </div>
          <label className="toggle" title="Lower resolution, no shadows or decorations, 30 fps">
            <input type="checkbox" checked={simple} onChange={(e) => setSimple(e.target.checked)} /> Simple mode
          </label>
          <button onClick={() => setPanels((p) => !p)} title="Show/hide panels (H)">
            {panels ? "Hide panels" : "Show panels"}
          </button>
          <button onClick={() => setHelp((h) => !h)} title="Help (?)" aria-label="Help">
            ?
          </button>
        </div>
      </header>

      {error && <div className="error panel">⚠ {error}</div>}

      {panels && pb && (
        <div className="feed-area">
          <EventFeed pb={pb} selected={selected} onSelectOrder={setSelectedState} />
        </div>
      )}

      {panels && pb && doc && (
        <aside className="right">
          <ConfigCard doc={doc} />
          <StatusPanel pb={pb} />
          <OrderInspector
            pb={pb}
            selected={selected}
            follow={follow}
            onSelect={setSelectedState}
            onFollow={setFollow}
            onJumpToNextEvent={actions.jumpToOrderEvent}
          />
        </aside>
      )}

      {pb && (
        <PlaybackBar
          pb={pb}
          playing={playing}
          speed={speed}
          onPlayPause={actions.playPause}
          onRestart={actions.restart}
          onStep={actions.step}
          onStepBack={actions.stepBack}
          onSpeed={actions.speed}
          onSeek={actions.seek}
        />
      )}

      {!panels && pb && (
        <div className="mini panel">
          <b>{doc?.scenario.scenario_id}</b> · t = {pb.clock.toFixed(2)} min ·{" "}
          {STATIONS.map((s) => `${s === "qc" ? "QC" : s} q ${pb.queues[s].length}`).join(" · ")} · done {pb.departed.length}/
          {pb.doc.run.orders_accepted}
        </div>
      )}

      {help && (
        <div className="help panel" role="dialog" aria-label="Help">
          <button className="icon close" onClick={() => setHelp(false)} aria-label="Close help">
            ×
          </button>
          <h2>How to read the warehouse</h2>
          <ul>
            <li>Each box is one order. Light colour = waiting in a FIFO queue; strong colour = being served.</li>
            <li>Queues snake back from an arrow that points at the station; the box next to the arrow is served next.</li>
            <li>Pickers walk into their aisle and back while picking; the walk follows the trace's start and end times.</li>
            <li>Moving between stations is animation only: in the model, transfers take 0 minutes.</li>
            <li>Every count, worker assignment and time comes from the Python trace; nothing is simulated here.</li>
          </ul>
          <h2>Keys</h2>
          <p>
            <kbd>Space</kbd> play/pause · <kbd>→</kbd> next event · <kbd>←</kbd> previous event · <kbd>R</kbd> restart ·{" "}
            <kbd>1</kbd>/<kbd>2</kbd>/<kbd>3</kbd> cameras · <kbd>F</kbd> follow order · <kbd>H</kbd> hide panels ·{" "}
            <kbd>Esc</kbd> clear selection
          </p>
          <p className="muted">Mouse: drag to orbit, right-drag to pan, scroll to zoom, click an order to inspect it.</p>
        </div>
      )}
    </div>
  );
}
