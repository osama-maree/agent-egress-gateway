import { describe, expect, it } from "vitest";

import type { AgentEvent, ChatItem } from "../types";
import { applyAgentEvent, toHistory } from "./useChat";

const run = (events: AgentEvent[], start: ChatItem[] = []) => events.reduce(applyAgentEvent, start);

describe("applyAgentEvent", () => {
  it("attaches a tool result to its call", () => {
    const items = run([
      { type: "assistant", text: "Listing notes.", final: false },
      { type: "tool_call", id: "call_1", language: "bash", code: "mcp-call notes list_notes" },
      { type: "tool_result", id: "call_1", exit_code: 0, stdout: "[]", stderr: "", duration_ms: 40, timed_out: false },
      { type: "assistant", text: "No notes yet.", final: true },
      { type: "done" },
    ]);

    expect(items.map((item) => item.kind)).toEqual(["assistant", "tool", "assistant"]);
    const tool = items[1] as Extract<ChatItem, { kind: "tool" }>;
    expect(tool.result?.stdout).toBe("[]");
  });

  it("keeps a result whose call was rejected before running", () => {
    const items = run([
      { type: "tool_result", id: "bad", exit_code: 2, stdout: "", stderr: "unknown tool", duration_ms: 0, timed_out: false },
    ]);
    expect(items).toHaveLength(1);
    expect(items[0].kind).toBe("tool");
  });

  it("records errors", () => {
    const items = run([{ type: "error", message: "model API returned 401" }]);
    expect(items[0]).toMatchObject({ kind: "error", message: "model API returned 401" });
  });
});

describe("toHistory", () => {
  it("keeps user turns and final answers only", () => {
    const items: ChatItem[] = [
      { kind: "user", id: "1", text: "List my notes" },
      { kind: "assistant", id: "2", text: "Listing notes.", final: false },
      { kind: "tool", id: "3", language: "bash", code: "ls" },
      { kind: "assistant", id: "4", text: "Here they are.", final: true },
      { kind: "error", id: "5", message: "boom" },
    ];
    expect(toHistory(items)).toEqual([
      { role: "user", content: "List my notes" },
      { role: "assistant", content: "Here they are." },
    ]);
  });
});
