import { createSseParser } from "./lib/sse";
import type { AgentEvent, EgressEvent, Info, StreamStatus } from "./types";

export interface HistoryMessage {
  role: "user" | "assistant";
  content: string;
}

export async function fetchInfo(): Promise<Info> {
  const resp = await fetch("/api/info");
  if (!resp.ok) throw new Error(`info: HTTP ${resp.status}`);
  return resp.json();
}

export async function fetchRecentEgress(): Promise<EgressEvent[]> {
  const resp = await fetch("/api/egress/recent");
  if (!resp.ok) throw new Error(`egress: HTTP ${resp.status}`);
  return resp.json();
}

export async function streamChat(
  messages: HistoryMessage[],
  onEvent: (event: AgentEvent) => void,
  signal?: AbortSignal,
): Promise<void> {
  const resp = await fetch("/api/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ messages }),
    signal,
  });
  if (!resp.ok || !resp.body) {
    throw new Error(`The api answered HTTP ${resp.status}.`);
  }

  const push = createSseParser((data) => onEvent(JSON.parse(data) as AgentEvent));
  const reader = resp.body.pipeThrough(new TextDecoderStream()).getReader();
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    push(value);
  }
}

/** Live gateway events. Returns a function that closes the stream. */
export function subscribeEgress(
  onEvent: (event: EgressEvent) => void,
  onStatus: (status: StreamStatus) => void,
): () => void {
  const source = new EventSource("/api/egress");
  source.onopen = () => onStatus("live");
  source.onerror = () => onStatus("reconnecting");
  source.onmessage = (message) => onEvent(JSON.parse(message.data) as EgressEvent);
  return () => source.close();
}
