import { useCallback, useRef, useState } from "react";

import { streamChat, type HistoryMessage } from "../api";
import type { AgentEvent, ChatItem } from "../types";

let counter = 0;
const nextId = () => `item-${++counter}`;

/** Fold one streamed agent event into the list of chat items. */
export function applyAgentEvent(items: ChatItem[], event: AgentEvent): ChatItem[] {
  switch (event.type) {
    case "assistant":
      return [...items, { kind: "assistant", id: nextId(), text: event.text, final: event.final }];
    case "tool_call":
      return [...items, { kind: "tool", id: event.id, language: event.language, code: event.code }];
    case "tool_result": {
      const { type: _type, id, ...result } = event;
      const index = items.findIndex((item) => item.kind === "tool" && item.id === id);
      if (index === -1) {
        // The tool call itself failed validation, so there is no call to attach to.
        return [...items, { kind: "tool", id, language: "?", code: "", result }];
      }
      const next = items.slice();
      next[index] = { ...(items[index] as Extract<ChatItem, { kind: "tool" }>), result };
      return next;
    }
    case "error":
      return [...items, { kind: "error", id: nextId(), message: event.message }];
    case "done":
      return items;
  }
}

/** The conversation as the api expects it: user turns and final answers only. */
export function toHistory(items: ChatItem[]): HistoryMessage[] {
  return items.flatMap((item): HistoryMessage[] => {
    if (item.kind === "user") return [{ role: "user", content: item.text }];
    if (item.kind === "assistant" && item.final) return [{ role: "assistant", content: item.text }];
    return [];
  });
}

export function useChat() {
  const [items, setItems] = useState<ChatItem[]>([]);
  const [running, setRunning] = useState(false);
  const itemsRef = useRef(items);
  itemsRef.current = items;

  const send = useCallback(async (text: string) => {
    const trimmed = text.trim();
    if (!trimmed) return;

    const withUser: ChatItem[] = [...itemsRef.current, { kind: "user", id: nextId(), text: trimmed }];
    setItems(withUser);
    setRunning(true);
    try {
      await streamChat(toHistory(withUser), (event) => setItems((current) => applyAgentEvent(current, event)));
    } catch (err) {
      const message = err instanceof Error ? err.message : String(err);
      setItems((current) => applyAgentEvent(current, { type: "error", message }));
    } finally {
      setRunning(false);
    }
  }, []);

  const reset = useCallback(() => setItems([]), []);

  return { items, running, send, reset };
}
