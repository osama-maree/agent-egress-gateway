/**
 * Incremental parser for a text/event-stream body.
 *
 * EventSource only does GET, and the chat endpoint is a POST, so its stream is
 * read with fetch and parsed here. Feed it chunks as they arrive; it calls
 * onData once per complete event with the joined `data:` lines. Comments and
 * other fields are ignored.
 */
export function createSseParser(onData: (data: string) => void) {
  let buffer = "";

  return function push(chunk: string) {
    buffer += chunk.replace(/\r\n/g, "\n");
    let boundary = buffer.indexOf("\n\n");
    while (boundary !== -1) {
      const block = buffer.slice(0, boundary);
      buffer = buffer.slice(boundary + 2);
      const data = block
        .split("\n")
        .filter((line) => line.startsWith("data:"))
        .map((line) => line.slice(5).replace(/^ /, ""))
        .join("\n");
      if (data) onData(data);
      boundary = buffer.indexOf("\n\n");
    }
  };
}
