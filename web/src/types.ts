/** Events streamed by POST /api/chat. */
export type AgentEvent =
  | { type: "assistant"; text: string; final: boolean }
  | { type: "tool_call"; id: string; language: string; code: string }
  | ({ type: "tool_result"; id: string } & ToolResult)
  | { type: "error"; message: string }
  | { type: "done" };

export interface ToolResult {
  exit_code: number;
  stdout: string;
  stderr: string;
  duration_ms: number;
  timed_out: boolean;
}

/** One request seen by the gateway. Credential values arrive already masked. */
export interface EgressEvent {
  id: string;
  time: number;
  method: string;
  host: string;
  path: string;
  outcome: "forwarded" | "blocked" | "error";
  received_headers: Record<string, string>;
  status?: number;
  reason?: string;
  duration_ms?: number;
  upstream_url?: string;
  stripped_headers?: string[];
  injected_header?: string | null;
  forwarded_headers?: Record<string, string>;
}

export interface Upstream {
  host: string;
  description: string;
}

export interface Info {
  runtime: "builtin" | "langgraph";
  model: string;
  offline: boolean;
  upstreams: Upstream[];
}

export type ChatItem =
  | { kind: "user"; id: string; text: string }
  | { kind: "assistant"; id: string; text: string; final: boolean }
  | { kind: "tool"; id: string; language: string; code: string; result?: ToolResult }
  | { kind: "error"; id: string; message: string };

export type StreamStatus = "connecting" | "live" | "reconnecting";
