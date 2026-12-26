import { useCallback, useEffect, useRef, useState } from "react";
import { parseError } from "../utils/errors";

// Loads data on mount (and when deps change). `reload()` refetches without flashing the spinner.
export function useLoad(fn, deps = []) {
  const [state, setState] = useState({ data: null, loading: true, error: "" });
  const alive = useRef(true);
  const run = useCallback(
    async (silent = false) => {
      if (!silent) setState((s) => ({ ...s, loading: true, error: "" }));
      try {
        const data = await fn();
        if (alive.current) setState({ data, loading: false, error: "" });
      } catch (err) {
        if (alive.current) setState((s) => ({ ...s, loading: false, error: parseError(err).message || "Could not load this." }));
      }
    },
    // eslint-disable-next-line react-hooks/exhaustive-deps
    deps
  );
  useEffect(() => {
    alive.current = true;
    run();
    return () => {
      alive.current = false;
    };
  }, [run]);
  return { ...state, reload: () => run(true), setData: (data) => setState((s) => ({ ...s, data })) };
}
