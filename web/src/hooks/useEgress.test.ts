import { describe, expect, it } from "vitest";

import type { EgressEvent } from "../types";
import { mergeEvents } from "./useEgress";

const event = (id: string): EgressEvent => ({
  id,
  time: 0,
  method: "GET",
  host: "github",
  path: "/",
  outcome: "forwarded",
  received_headers: {},
});

describe("mergeEvents", () => {
  it("puts the newest first and skips duplicates", () => {
    const afterBacklog = mergeEvents([], [event("a"), event("b")]);
    expect(afterBacklog.map((e) => e.id)).toEqual(["b", "a"]);

    const afterLive = mergeEvents(afterBacklog, [event("b"), event("c")]);
    expect(afterLive.map((e) => e.id)).toEqual(["c", "b", "a"]);
  });

  it("keeps at most 300 events", () => {
    const many = Array.from({ length: 350 }, (_, i) => event(String(i)));
    expect(mergeEvents([], many)).toHaveLength(300);
  });
});
