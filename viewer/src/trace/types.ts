// Types for the JSON trace written by the Python simulation
// (warehouse_sim/simulation/trace.py). The viewer only READS these files;
// it never simulates anything itself.

export const SUPPORTED_SCHEMA = "warehouse-order-picking-trace";
export const SUPPORTED_MAJOR = 1;

export type StationId = "picking" | "packing" | "qc";
export const STATIONS: StationId[] = ["picking", "packing", "qc"];

export type EventType =
  | "run_start"
  | "arrive"
  | "start"
  | "end"
  | "depart"
  | "arrivals_closed"
  | "run_end";

export interface TraceEvent {
  seq: number; // global order of events; breaks ties at equal times
  t: number; // simulation time, minutes
  type: EventType;
  order: number | null;
  station: StationId | null;
  worker: string | null;
  source: string | null; // for arrive: external | picking | packing
  q: number | null; // queue length at `station` right after the event
  busy: number | null; // busy workers at `station` right after the event
}

export interface ScenarioInfo {
  scenario_id: string;
  label: string;
  pickers: number;
  packers: number;
  qc_inspectors: number;
  mean_interarrival_min: number;
  arrival_rate_per_min: number;
  arrival_rate_per_hour: number;
  arrival_window_min: number;
  pick_mean_min: number;
  pick_sd_min: number;
  pack_min_min: number;
  pack_max_min: number;
  qc_time_min: number;
}

export interface RunInfo {
  seed: number;
  replication: number | null;
  arrival_window_min: number;
  end_time_min: number;
  orders_accepted: number;
  rejected_pick_draws: number;
  initial_state: string;
  queue_discipline: string;
  transfer_time_min: number;
  worker_choice: string;
}

export interface StationInfo {
  id: StationId;
  label: string;
  workers: string[];
}

export interface TraceDocument {
  schema: string;
  schema_version: string;
  generator: { package: string; version: string; simpy: string; python: string };
  time_unit: "minutes";
  scenario: ScenarioInfo;
  run: RunInfo;
  stations: StationInfo[];
  events: TraceEvent[];
  summary: Record<string, number>;
}

export interface TraceIndexEntry {
  scenario_id: string;
  label: string;
  file: string;
  pickers: number;
  packers: number;
  qc_inspectors: number;
  mean_interarrival_min: number;
  seed: number;
  replication: number;
  orders_accepted: number;
  events: number;
}

export interface TraceIndex {
  schema: string;
  schema_version: string;
  time_unit: string;
  default_scenario: string;
  traces: TraceIndexEntry[];
}
