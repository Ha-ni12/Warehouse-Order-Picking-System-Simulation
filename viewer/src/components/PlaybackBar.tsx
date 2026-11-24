import type { Playback } from "../trace/playback";

export const SPEEDS = [0.25, 0.5, 1, 2, 5, 10, 20, 60];

interface Props {
  pb: Playback;
  playing: boolean;
  speed: number;
  onPlayPause: () => void;
  onRestart: () => void;
  onStep: () => void;
  onStepBack: () => void;
  onSpeed: (s: number) => void;
  onSeek: (t: number) => void;
}

export function PlaybackBar({ pb, playing, speed, onPlayPause, onRestart, onStep, onStepBack, onSpeed, onSeek }: Props) {
  const end = pb.endTime;
  const pct = (pb.window / end) * 100;
  return (
    <div className="playback panel" role="toolbar" aria-label="Playback controls">
      <div className="buttons">
        <button onClick={onRestart} title="Restart (R)" aria-label="Restart">
          ⏮
        </button>
        <button onClick={onStepBack} title="Previous event (←)" aria-label="Previous event" disabled={pb.cursor === 0}>
          ◀︎
        </button>
        <button className="primary" onClick={onPlayPause} title="Play / pause (Space)" aria-label={playing ? "Pause" : "Play"}>
          {playing ? "❚❚ Pause" : "▶ Play"}
        </button>
        <button onClick={onStep} title="Step to next event (→)" aria-label="Step to next event" disabled={pb.done}>
          Step ▶︎|
        </button>
      </div>
      <label className="speed" title="Simulated minutes per real second. Changes only the display, never simulated times.">
        Speed
        <select value={speed} onChange={(e) => onSpeed(Number(e.target.value))}>
          {SPEEDS.map((s) => (
            <option key={s} value={s}>
              {s} min/s
            </option>
          ))}
        </select>
      </label>
      <div className="scrub">
        <input
          type="range"
          min={0}
          max={end}
          step="any"
          value={pb.clock}
          onChange={(e) => {
            // Snap the last 0.01 min to the exact end so the final events are applied.
            const t = Number(e.target.value);
            onSeek(t >= end - 0.01 ? end : t);
          }}
          aria-label="Simulation time"
        />
        <div className="scrub-marks" aria-hidden>
          <span style={{ left: `${pct}%` }} title="Arrival window closes">
            {pb.window}
          </span>
        </div>
        <div className="scrub-labels">
          <span>0</span>
          <span>
            event {pb.cursor.toLocaleString()} / {pb.events.length.toLocaleString()}
          </span>
          <span>{end.toFixed(1)} min</span>
        </div>
      </div>
    </div>
  );
}
