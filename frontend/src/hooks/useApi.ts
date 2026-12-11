import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "../services/api";
import type { Run } from "../types";

/** Chargement d'une ressource avec rechargement manuel et rafraîchissement global. */
export function useApi<T>(fn: () => Promise<T>, deps: unknown[] = []) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const fnRef = useRef(fn);
  fnRef.current = fn;
  const reload = useCallback(async () => {
    setLoading(true);
    try {
      setData(await fnRef.current());
      setError(null);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }, []);
  useEffect(() => {
    reload();
    const h = () => reload();
    window.addEventListener("twin:updated", h);
    return () => window.removeEventListener("twin:updated", h);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);
  return { data, error, loading, reload, setData };
}

export const notifyTwinUpdated = () => window.dispatchEvent(new Event("twin:updated"));

/** Suit un run jusqu'à la fin (polling), puis notifie toute l'application. */
export function useRunTracker() {
  const [run, setRun] = useState<Run | null>(null);
  const [error, setError] = useState<string | null>(null);
  const timer = useRef<number | null>(null);

  const track = useCallback((id: number) => {
    setError(null);
    const tick = async () => {
      try {
        const r = await api.run(id);
        setRun(r);
        if (r.status === "completed" || r.status === "failed") {
          if (r.status === "failed") setError(r.error ?? "échec");
          notifyTwinUpdated();
          return;
        }
      } catch (e) {
        setError((e as Error).message);
        return;
      }
      timer.current = window.setTimeout(tick, 800);
    };
    tick();
  }, []);

  useEffect(() => () => { if (timer.current) window.clearTimeout(timer.current); }, []);
  return { run, setRun, track, error };
}
