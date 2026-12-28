import Stack from "@mui/material/Stack";
import Typography from "@mui/material/Typography";

import { CodeBlock } from "./CodeBlock";

const FENCE = /```[a-zA-Z]*\n?([\s\S]*?)```/g;

/** Plain text with ``` fenced blocks rendered as code. Nothing else is interpreted. */
export function MessageText({ text, muted = false }: { text: string; muted?: boolean }) {
  const parts: { code: boolean; value: string }[] = [];
  let last = 0;
  for (const match of text.matchAll(FENCE)) {
    if (match.index > last) parts.push({ code: false, value: text.slice(last, match.index) });
    parts.push({ code: true, value: match[1].replace(/\n$/, "") });
    last = match.index + match[0].length;
  }
  if (last < text.length) parts.push({ code: false, value: text.slice(last) });

  return (
    <Stack spacing={1} data-testid="agent-message">
      {parts
        .filter((part) => part.value.trim())
        .map((part, index) =>
          part.code ? (
            <CodeBlock key={index} wrap>
              {part.value}
            </CodeBlock>
          ) : (
            <Typography
              key={index}
              variant="body2"
              color={muted ? "text.secondary" : "text.primary"}
              sx={{ whiteSpace: "pre-wrap", fontStyle: muted ? "italic" : "normal" }}
            >
              {part.value.trim()}
            </Typography>
          ),
        )}
    </Stack>
  );
}
