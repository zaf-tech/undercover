import { useCallback, useEffect, useState } from "react";

export const POLL_MS = 2000;

interface Loaded<T> {
  data: T | undefined;
  error: string | undefined;
  reload: () => void;
}

/** Load data, and load it again every two seconds while keepPolling says so. */
export function usePolled<T>(
  load: () => Promise<T>,
  keepPolling: (data: T) => boolean,
): Loaded<T> {
  const [data, setData] = useState<T>();
  const [error, setError] = useState<string>();
  const [version, setVersion] = useState(0);

  useEffect(() => {
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const tick = () => {
      load()
        .then((loaded) => {
          if (cancelled) return;
          setData(loaded);
          setError(undefined);
          if (keepPolling(loaded)) timer = setTimeout(tick, POLL_MS);
        })
        .catch((reason: unknown) => {
          if (cancelled) return;
          setError(reason instanceof Error ? reason.message : String(reason));
          timer = setTimeout(tick, POLL_MS);
        });
    };
    tick();
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [load, keepPolling, version]);

  const reload = useCallback(() => {
    setVersion((v) => v + 1);
  }, []);

  return { data, error, reload };
}

/** The current location hash, kept up to date. */
export function useHash(): string {
  const [hash, setHash] = useState(window.location.hash);
  useEffect(() => {
    const update = () => {
      setHash(window.location.hash);
    };
    window.addEventListener("hashchange", update);
    return () => {
      window.removeEventListener("hashchange", update);
    };
  }, []);
  return hash;
}
