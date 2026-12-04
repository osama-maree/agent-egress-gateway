import { useCallback, useEffect, useState } from "react";

import { fetchRecentEgress, subscribeEgress } from "../api";
import type { EgressEvent, StreamStatus } from "../types";

const LIMIT = 300;

/** Add events newest-first, skipping ids already shown. */
export function mergeEvents(current: EgressEvent[], incoming: EgressEvent[]): EgressEvent[] {
  const known = new Set(current.map((event) => event.id));
  const fresh = incoming.filter((event) => !known.has(event.id)).reverse();
  return [...fresh, ...current].slice(0, LIMIT);
}

export function useEgress() {
  const [events, setEvents] = useState<EgressEvent[]>([]);
  const [status, setStatus] = useState<StreamStatus>("connecting");

  useEffect(() => {
    let cancelled = false;
    fetchRecentEgress()
      .then((recent) => !cancelled && setEvents((current) => mergeEvents(current, recent)))
      .catch(() => undefined); // the live stream will fill in once the api is up

    const close = subscribeEgress(
      (event) => setEvents((current) => mergeEvents(current, [event])),
      setStatus,
    );
    return () => {
      cancelled = true;
      close();
    };
  }, []);

  const clear = useCallback(() => setEvents([]), []);
  return { events, status, clear };
}
