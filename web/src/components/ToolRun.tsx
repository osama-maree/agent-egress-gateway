import TerminalRoundedIcon from "@mui/icons-material/TerminalRounded";
import Box from "@mui/material/Box";
import Button from "@mui/material/Button";
import Chip from "@mui/material/Chip";
import CircularProgress from "@mui/material/CircularProgress";
import Collapse from "@mui/material/Collapse";
import Stack from "@mui/material/Stack";
import Typography from "@mui/material/Typography";
import { useState } from "react";

import { surface } from "../theme";
import type { ChatItem, ToolResult } from "../types";
import { CodeBlock } from "./CodeBlock";

type ToolItem = Extract<ChatItem, { kind: "tool" }>;

function ResultChip({ result, running }: { result?: ToolResult; running: boolean }) {
  if (!result) {
    return running ? (
      <Chip size="small" variant="outlined" icon={<CircularProgress size={10} />} label="running" />
    ) : (
      <Chip size="small" variant="outlined" label="no result" />
    );
  }
  if (result.timed_out) return <Chip size="small" color="warning" variant="outlined" label="timed out" />;
  return (
    <Chip
      size="small"
      variant="outlined"
      color={result.exit_code === 0 ? "success" : "error"}
      label={`exit ${result.exit_code}`}
      data-testid="tool-run-exit-code"
    />
  );
}

export function ToolRun({ item, running }: { item: ToolItem; running: boolean }) {
  const [showCode, setShowCode] = useState(false);
  const { result } = item;
  const output = result ? [result.stdout, result.stderr].filter(Boolean).join("\n").trimEnd() : "";

  return (
    <Box data-testid="tool-run" sx={{ border: 1, borderColor: "divider", borderRadius: 2, bgcolor: surface.raised, p: 1.25 }}>
      <Stack direction="row" spacing={1} sx={{ alignItems: "center", mb: showCode || result ? 1 : 0 }}>
        <TerminalRoundedIcon fontSize="small" sx={{ color: "secondary.main" }} />
        <Typography variant="body2" sx={{ fontWeight: 500, mr: "auto" }}>
          Ran {item.language} in the sandbox
        </Typography>
        {result && (
          <Typography variant="caption" color="text.secondary">
            {result.duration_ms} ms
          </Typography>
        )}
        <ResultChip result={result} running={running} />
        {item.code && (
          <Button size="small" onClick={() => setShowCode((value) => !value)} sx={{ minWidth: 0, px: 1 }}>
            {showCode ? "Hide script" : "Script"}
          </Button>
        )}
      </Stack>
      <Collapse in={showCode} unmountOnExit>
        <CodeBlock label="script" sx={{ mb: result ? 1 : 0 }}>
          {item.code}
        </CodeBlock>
      </Collapse>
      {result && (
        <CodeBlock label="output" testId="tool-run-output" wrap maxHeight={240} sx={{ color: result.exit_code === 0 ? "text.primary" : "error.light" }}>
          {output || "(no output)"}
        </CodeBlock>
      )}
    </Box>
  );
}
