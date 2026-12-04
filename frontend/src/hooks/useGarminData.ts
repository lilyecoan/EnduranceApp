"use client";
import { useState, useEffect } from "react";
import { useAuth } from "@clerk/nextjs";
import { EMPTY_SNAPSHOT, fetchGarminSnapshot, type GarminSnapshot, type SnapshotSource } from "@/lib/garminApi";

const REFRESH_MS = 5 * 60 * 1000; // refresh every 5 minutes

export function useGarminData(refreshKey = 0) {
  const { getToken } = useAuth();
  const [data, setData] = useState<GarminSnapshot>(EMPTY_SNAPSHOT);
  const [source, setSource] = useState<SnapshotSource>("none");
  const [asOf, setAsOf] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;

    async function load() {
      const token = await getToken();
      const result = await fetchGarminSnapshot(token);
      if (cancelled) return;
      setData(result.data);
      setSource(result.source);
      setAsOf(result.asOf);
      setLoading(false);
    }

    load();
    const timer = setInterval(load, REFRESH_MS);
    return () => {
      cancelled = true;
      clearInterval(timer);
    };
  }, [getToken, refreshKey]);

  return { data, source, isLive: source === "live", asOf, loading };
}
