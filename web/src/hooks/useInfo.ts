import { useEffect, useState } from "react";

import { fetchInfo } from "../api";
import type { Info } from "../types";

export function useInfo(): Info | null {
  const [info, setInfo] = useState<Info | null>(null);

  useEffect(() => {
    let cancelled = false;
    fetchInfo()
      .then((value) => !cancelled && setInfo(value))
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, []);

  return info;
}
