import { useCallback, useEffect, useState } from "react";

import { api } from "./api";

// useFetch(url) loads data and gives back { data, error, reload }.
export function useFetch(path) {
  const [state, setState] = useState({ data: null, error: "", loading: true });
  const [version, setVersion] = useState(0);
  const reload = useCallback(() => setVersion((v) => v + 1), []);

  useEffect(() => {
    let cancelled = false; // ignore answers that arrive after the path changed
    setState((s) => ({ ...s, loading: true, error: "" }));
    api(path)
      .then((data) => !cancelled && setState({ data, error: "", loading: false }))
      .catch((e) => !cancelled && setState({ data: null, error: e.message, loading: false }));
    return () => {
      cancelled = true;
    };
  }, [path, version]);

  return { ...state, reload };
}
