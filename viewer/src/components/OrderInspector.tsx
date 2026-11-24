import { type FormEvent, useState } from "react";
import { COLORS } from "../scene/layout";
import { fmtNum, STATION_NAME, STATION_SHORT } from "../trace/format";
import type { Playback } from "../trace/playback";
import { STATIONS } from "../trace/types";

interface Props {
  pb: Playback;
  selected: number | null;
  follow: boolean;
  onSelect: (id: number | null) => void;
  onFollow: (on: boolean) => void;
  onJumpToNextEvent: () => void;
}

/** Details of one order, showing only what has happened up to the current event. */
export function OrderInspector({ pb, selected, follow, onSelect, onFollow, onJumpToNextEvent }: Props) {
  const [query, setQuery] = useState("");
  const find = (e: FormEvent) => {
    e.preventDefault();
    const id = Number(query);
    if (Number.isInteger(id) && pb.orders.has(id)) onSelect(id);
  };
  const max = pb.orderIds.length;

  return (
    <section className="panel inspector">
      <h2>Order inspector</h2>
      <form className="find" onSubmit={find}>
        <label>
          Find order
          <input
            type="number"
            min={1}
            max={max}
            placeholder={`1–${max}`}
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
        </label>
        <button type="submit">Inspect</button>
      </form>
      {selected == null ? (
        <p className="muted">Click a box (order) or a busy worker in the 3D view, or type an order number.</p>
      ) : (
        <OrderDetails pb={pb} id={selected} follow={follow} onClose={() => onSelect(null)} onFollow={onFollow} onJump={onJumpToNextEvent} />
      )}
    </section>
  );
}

function OrderDetails({
  pb,
  id,
  follow,
  onClose,
  onFollow,
  onJump,
}: {
  pb: Playback;
  id: number;
  follow: boolean;
  onClose: () => void;
  onFollow: (on: boolean) => void;
  onJump: () => void;
}) {
  const o = pb.orders.get(id);
  if (!o) return <p className="muted">Order #{id} is not in this trace.</p>;
  const st = pb.status.get(id)!;
  const clock = pb.clock;
  const known = (seq?: number) => pb.isKnown(seq);

  let statusText: string;
  let statusColor: string = COLORS.receiving;
  switch (st.kind) {
    case "pending":
      statusText = "Has not arrived yet at this point in the run.";
      break;
    case "queued": {
      const pos = pb.queuePosition(id, st.station);
      const arrive = o.stages[st.station].arrive ?? clock;
      statusText = `Waiting for ${STATION_SHORT[st.station]}: position ${pos + 1} of ${pb.queues[st.station].length} in the FIFO queue, waiting ${(clock - arrive).toFixed(2)} min so far.`;
      statusColor = COLORS[st.station];
      break;
    }
    case "service":
      statusText = `Being served at ${STATION_SHORT[st.station]} by ${st.worker} (${Math.round(pb.serviceProgress(id, st.station) * 100)}% done).`;
      statusColor = COLORS[st.station];
      break;
    case "handoff":
      statusText = `Finished ${STATION_SHORT[st.station]}; moves on at this same instant (zero transfer time).`;
      statusColor = COLORS[st.station];
      break;
    case "departed":
      statusText = `Departed after QC at ${o.depart!.toFixed(2)} min.`;
      statusColor = COLORS.dispatch;
      break;
  }

  const arrival = o.stages.picking.arrive;
  const arrived = known(o.stages.picking.arriveSeq);
  let totalWait = 0;
  let totalService = 0;
  const departed = known(o.departSeq);

  // The order's next event after the cursor (for "jump to next event").
  const nextSeq = [
    ...STATIONS.flatMap((s) => [o.stages[s].arriveSeq, o.stages[s].startSeq, o.stages[s].endSeq]),
    o.departSeq,
  ].find((seq) => seq != null && seq >= pb.cursor);

  return (
    <div className="order">
      <div className="order-head">
        <span className="order-id">Order #{id}</span>
        <label className="toggle">
          <input type="checkbox" checked={follow} onChange={(e) => onFollow(e.target.checked)} /> Follow
        </label>
        <button className="icon" onClick={onClose} title="Clear selection (Esc)" aria-label="Clear selection">
          ×
        </button>
      </div>
      <p className="order-status" style={{ borderColor: statusColor }}>
        {statusText}
      </p>
      <table className="stages">
        <thead>
          <tr>
            <th>Stage</th>
            <th>Arrive</th>
            <th>Start</th>
            <th>Wait</th>
            <th>End</th>
          </tr>
        </thead>
        <tbody>
          {STATIONS.map((s) => {
            const g = o.stages[s];
            const a = known(g.arriveSeq) ? g.arrive : undefined;
            const b = known(g.startSeq) ? g.start : undefined;
            const e = known(g.endSeq) ? g.end : undefined;
            let wait: string = "—";
            if (a != null && b != null) {
              wait = fmtNum(b - a);
              totalWait += b - a;
            } else if (a != null) {
              wait = `${fmtNum(clock - a)}…`;
            }
            if (b != null && e != null) totalService += e - b;
            return (
              <tr key={s}>
                <th title={STATION_NAME[s]}>
                  <span className="chip" style={{ background: COLORS[s] }} />
                  {s === "qc" ? "QC" : STATION_NAME[s]}
                  {b != null && <small className="by">{g.worker}</small>}
                </th>
                <td className="num">{fmtNum(a)}</td>
                <td className="num">{fmtNum(b)}</td>
                <td className="num">{wait}</td>
                <td className="num">{fmtNum(e)}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
      <dl className="order-sum">
        <dt>External arrival</dt>
        <dd>{arrived ? `${arrival!.toFixed(2)} min` : "—"}</dd>
        <dt>Completed (QC end)</dt>
        <dd>{departed ? `${o.depart!.toFixed(2)} min` : "not yet"}</dd>
        <dt>Cycle time</dt>
        <dd>
          {departed
            ? `${(o.depart! - arrival!).toFixed(2)} min (QC end − external arrival)`
            : arrived
              ? `${(clock - arrival!).toFixed(2)} min so far`
              : "—"}
        </dd>
        {departed && (
          <>
            <dt>Waiting / service</dt>
            <dd>
              {totalWait.toFixed(2)} min waiting + {totalService.toFixed(2)} min service
            </dd>
          </>
        )}
      </dl>
      <div className="order-actions">
        <button onClick={onJump} disabled={nextSeq == null}>
          Step to #{id}'s next event ⏭
        </button>
      </div>
    </div>
  );
}
