import { COLORS } from "../scene/layout";
import { fmtHours, STATION_NAME } from "../trace/format";
import type { Playback } from "../trace/playback";
import { STATIONS } from "../trace/types";

/** Clock, per-station queue/busy counts and totals: all rebuilt from the trace. */
export function StatusPanel({ pb }: { pb: Playback }) {
  const W = pb.window;
  const clock = pb.clock;
  let phase: string;
  if (pb.finished && pb.done) {
    phase = `Run complete at ${pb.endTime.toFixed(2)} min · overtime ${Math.max(0, pb.endTime - W).toFixed(2)} min`;
  } else if (clock < W) {
    phase = `Arrivals open · window closes at ${W} min (${(W - clock).toFixed(1)} min left)`;
  } else {
    phase = `Arrivals closed · finishing accepted orders (overtime ${(clock - W).toFixed(1)} min)`;
  }
  const ok = pb.issues.length === 0;
  return (
    <section className="panel status">
      <div className="clock" aria-live="off">
        <span className="clock-label">Simulation clock</span>
        <span className="clock-value">
          {clock.toFixed(2)}
          <small> min</small>
        </span>
        <span className="clock-sub">{fmtHours(clock)} into the run</span>
        <span className={clock < W ? "phase open" : "phase closed"}>{phase}</span>
      </div>
      <table className="stations">
        <thead>
          <tr>
            <th>Stage</th>
            <th title="Orders waiting (not yet in service)">Queue</th>
            <th title="Busy workers / workers">Busy</th>
            <th>Idle</th>
          </tr>
        </thead>
        <tbody>
          {STATIONS.map((s) => {
            const busy = pb.busyCount(s);
            const total = pb.workers[s].length;
            return (
              <tr key={s}>
                <th>
                  <span className="chip" style={{ background: COLORS[s] }} />
                  {STATION_NAME[s]}
                </th>
                <td className="num">{pb.queues[s].length}</td>
                <td className="num">
                  {busy}/{total}
                  <span className="workers">
                    {pb.workers[s].map((w) => (
                      <i
                        key={w}
                        title={`${w}: ${pb.assignment.get(w) != null ? `serving #${pb.assignment.get(w)}` : "idle"}`}
                        style={{ background: pb.assignment.get(w) != null ? COLORS[s] : undefined }}
                      />
                    ))}
                  </span>
                </td>
                <td className="num">{total - busy}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
      <dl className="totals">
        <div>
          <dt>Accepted so far</dt>
          <dd>{pb.accepted}</dd>
        </div>
        <div>
          <dt>In system</dt>
          <dd>{pb.inSystem()}</dd>
        </div>
        <div>
          <dt>Completed</dt>
          <dd>
            {pb.departed.length}
            <small> / {pb.doc.run.orders_accepted}</small>
          </dd>
        </div>
      </dl>
      <p className={ok ? "check ok" : "check bad"} title="The viewer rebuilds every queue and worker from the events and compares with the q/busy values the simulation logged.">
        {ok
          ? `✓ Trace check: rebuilt state matches the log (${pb.verifiedEvents.toLocaleString()} events verified)`
          : `⚠ Trace check failed: ${pb.issues[0]}`}
      </p>
    </section>
  );
}
