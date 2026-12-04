/** Today's wellness snapshot, built by the backend from the athlete's own data. */
export type GarminSnapshot = {
  hrv_rmssd: number | null;
  hrv_baseline: number | null;
  hrv_5day_avg: number | null;
  sleep_score: number | null;
  sleep_duration_seconds: number | null;
  training_readiness_score: number | null;
  ctl: number | null;
  atl: number | null;
  tsb: number | null;
  vo2_max: number | null;
  ftp: number | null;
  resting_hr: number | null;
  weight_kg: number | null;
  data_source: string | null;
  data_date: string | null;
};

/** "live": built from the athlete's data; "none": nothing synced or checked in yet; "error": couldn't load. */
export type SnapshotSource = "live" | "none" | "error";

export type GarminResult = { data: GarminSnapshot; source: SnapshotSource; asOf: string };

export const EMPTY_SNAPSHOT: GarminSnapshot = {
  hrv_rmssd: null, hrv_baseline: null, hrv_5day_avg: null, sleep_score: null,
  sleep_duration_seconds: null, training_readiness_score: null, ctl: null, atl: null,
  tsb: null, vo2_max: null, ftp: null, resting_hr: null, weight_kg: null,
  data_source: null, data_date: null,
};

const BACKEND = process.env.NEXT_PUBLIC_BACKEND_URL ?? "http://localhost:8000";

/** Fetch the snapshot. Missing values stay null; nothing is filled with sample data. */
export async function fetchGarminSnapshot(token: string | null): Promise<GarminResult> {
  const asOf = new Date().toISOString();
  if (!token) return { data: EMPTY_SNAPSHOT, source: "error", asOf };
  try {
    const res = await fetch(`${BACKEND}/api/v1/coaching/garmin/snapshot`, {
      headers: { Authorization: `Bearer ${token}` },
      cache: "no-store",
    });
    if (!res.ok) throw new Error(`Snapshot API ${res.status}`);
    const { source, ...rest } = (await res.json()) as Record<string, unknown>;
    return { data: { ...EMPTY_SNAPSHOT, ...rest } as GarminSnapshot, source: source === "live" ? "live" : "none", asOf };
  } catch {
    return { data: EMPTY_SNAPSHOT, source: "error", asOf };
  }
}
