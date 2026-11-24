import type { TraceDocument, TraceIndex } from "../trace/types";

interface PickerProps {
  index: TraceIndex;
  current: string;
  onSelect: (scenarioId: string) => void;
}

/** Compact 2 x 3 grid of the six scenarios: demand (rows) x pickers (columns). */
export function ScenarioPicker({ index, current, onSelect }: PickerProps) {
  const means = [...new Set(index.traces.map((t) => t.mean_interarrival_min))].sort((a, b) => b - a);
  const pickers = [...new Set(index.traces.map((t) => t.pickers))].sort((a, b) => a - b);
  return (
    <div className="scenario-picker" role="group" aria-label="Scenario">
      <span className="sp-title">Scenario</span>
      <div className="sp-grid">
        {means.map((m) => (
          <div className="sp-row" key={m}>
            <span className="sp-demand" title={`Mean time between arrivals ${m} min = ${(60 / m).toFixed(0)} orders per hour`}>
              1 per {m} min <small>({(60 / m).toFixed(0)}/h)</small>
            </span>
            {pickers.map((p) => {
              const t = index.traces.find((x) => x.pickers === p && x.mean_interarrival_min === m);
              if (!t) return <span key={p} />;
              const active = t.scenario_id === current;
              return (
                <button
                  key={p}
                  className={active ? "scenario active" : "scenario"}
                  onClick={() => onSelect(t.scenario_id)}
                  title={`${t.label} · ${t.scenario_id} · seed ${t.seed}`}
                  aria-pressed={active}
                >
                  {p} pickers
                </button>
              );
            })}
          </div>
        ))}
      </div>
    </div>
  );
}

/** The active configuration, seed and trace details. */
export function ConfigCard({ doc }: { doc: TraceDocument }) {
  const sc = doc.scenario;
  return (
    <section className="panel config-card">
      <h2>
        Active scenario <code>{sc.scenario_id}</code>
      </h2>
      <dl className="config">
        <dt>Staff</dt>
        <dd>
          <b>{sc.pickers} pickers</b> · {sc.packers} packers · {sc.qc_inspectors} QC
        </dd>
        <dt>Arrivals</dt>
        <dd>
          Exp, <b>mean {sc.mean_interarrival_min} min</b> (rate {sc.arrival_rate_per_min.toFixed(3)}/min = {sc.arrival_rate_per_hour.toFixed(0)}/h)
        </dd>
        <dt>Service</dt>
        <dd>
          N({sc.pick_mean_min}, sd {sc.pick_sd_min}) · U({sc.pack_min_min}, {sc.pack_max_min}) · {sc.qc_time_min} min
        </dd>
        <dt>Run</dt>
        <dd title={`Trace schema v${doc.schema_version}, ${doc.events.length} events, times in minutes`}>
          seed <b>{doc.run.seed}</b> · rep {doc.run.replication} · window {doc.run.arrival_window_min} min ·{" "}
          {doc.run.orders_accepted} orders
        </dd>
      </dl>
    </section>
  );
}
