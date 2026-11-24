import {
  SUPPORTED_MAJOR,
  SUPPORTED_SCHEMA,
  type TraceDocument,
  type TraceIndex,
} from "./types";

/** Throws a readable error if a document is not a trace this viewer understands. */
export function validateTrace(doc: TraceDocument, name = "trace"): TraceDocument {
  if (doc.schema !== SUPPORTED_SCHEMA) {
    throw new Error(`${name}: expected schema "${SUPPORTED_SCHEMA}", got "${doc.schema}"`);
  }
  const major = Number(String(doc.schema_version).split(".")[0]);
  if (major !== SUPPORTED_MAJOR) {
    throw new Error(`${name}: schema_version ${doc.schema_version} is not supported (need ${SUPPORTED_MAJOR}.x)`);
  }
  if (doc.time_unit !== "minutes") {
    throw new Error(`${name}: time_unit must be "minutes"`);
  }
  doc.events.forEach((ev, i) => {
    if (ev.seq !== i) throw new Error(`${name}: event ${i} has seq ${ev.seq}; events must be in seq order`);
    if (i > 0 && ev.t < doc.events[i - 1].t) throw new Error(`${name}: time goes backwards at seq ${ev.seq}`);
  });
  return doc;
}

const base = import.meta.env?.BASE_URL ?? "./";

export async function fetchIndex(): Promise<TraceIndex> {
  const res = await fetch(`${base}traces/index.json`);
  if (!res.ok) throw new Error(`Could not load traces/index.json (${res.status})`);
  return (await res.json()) as TraceIndex;
}

const cache = new Map<string, Promise<TraceDocument>>();

export function fetchTrace(file: string): Promise<TraceDocument> {
  let p = cache.get(file);
  if (!p) {
    p = fetch(`${base}traces/${file}`)
      .then((res) => {
        if (!res.ok) throw new Error(`Could not load traces/${file} (${res.status})`);
        return res.json() as Promise<TraceDocument>;
      })
      .then((doc) => validateTrace(doc, file));
    p.catch(() => cache.delete(file));
    cache.set(file, p);
  }
  return p;
}
