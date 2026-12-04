import { describe, expect, it } from "vitest";

import { createSseParser } from "./sse";

function collect() {
  const seen: string[] = [];
  return { seen, push: createSseParser((data) => seen.push(data)) };
}

describe("createSseParser", () => {
  it("emits one payload per event", () => {
    const { seen, push } = collect();
    push('data: {"a":1}\n\ndata: {"b":2}\n\n');
    expect(seen).toEqual(['{"a":1}', '{"b":2}']);
  });

  it("handles events split across chunks", () => {
    const { seen, push } = collect();
    push('data: {"type":"assi');
    expect(seen).toEqual([]);
    push('stant"}\n');
    push("\n");
    expect(seen).toEqual(['{"type":"assistant"}']);
  });

  it("ignores comments and joins multi-line data", () => {
    const { seen, push } = collect();
    push(": keep-alive\n\nevent: x\ndata: line one\ndata: line two\n\n");
    expect(seen).toEqual(["line one\nline two"]);
  });

  it("accepts CRLF line endings", () => {
    const { seen, push } = collect();
    push("data: ok\r\n\r\n");
    expect(seen).toEqual(["ok"]);
  });
});
