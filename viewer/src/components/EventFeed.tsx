import { COLORS } from "../scene/layout";
import { describeEvent } from "../trace/format";
import type { Playback } from "../trace/playback";

interface Props {
  pb: Playback;
  selected: number | null;
  onSelectOrder: (id: number) => void;
  rows?: number;
}

/** The most recent events, newest first, in exact logged sequence order. */
export function EventFeed({ pb, selected, onSelectOrder, rows = 12 }: Props) {
  const from = Math.max(0, pb.cursor - rows);
  const recent = pb.events.slice(from, pb.cursor).reverse();
  const next = pb.nextEvent;
  return (
    <section className="panel feed">
      <div className="feed-head">
        <h2>
          Event feed <small>newest first · equal times keep their logged seq order</small>
        </h2>
        {next && (
          <p className="next-event" title="The event that 'Step' will apply next">
            Next ▸ <code>#{next.seq}</code> at {next.t.toFixed(2)} min · {describeEvent(next, pb).replace(/\(.*?\)$/, "")}
          </p>
        )}
      </div>
      <ol className="events">
        {recent.length === 0 && <li className="muted">No events yet. Press play or step.</li>}
        {recent.map((ev, i) => {
          const color = ev.station ? COLORS[ev.station] : ev.type === "depart" ? COLORS.dispatch : COLORS.receiving;
          const mine = selected != null && ev.order === selected;
          return (
            <li key={ev.seq} className={`${i === 0 ? "latest" : ""} ${mine ? "mine" : ""}`}>
              <span className="seq">#{ev.seq}</span>
              <span className="t">{ev.t.toFixed(2)}</span>
              <span className="chip" style={{ background: color }} />
              <span className="what">
                {ev.order != null ? (
                  <button className="linklike" onClick={() => onSelectOrder(ev.order!)} title="Inspect this order">
                    {describeEvent(ev, pb)}
                  </button>
                ) : (
                  describeEvent(ev, pb)
                )}
              </span>
            </li>
          );
        })}
      </ol>
    </section>
  );
}
