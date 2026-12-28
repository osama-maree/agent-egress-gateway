import ShieldOutlinedIcon from "@mui/icons-material/ShieldOutlined";
import Box from "@mui/material/Box";
import Chip from "@mui/material/Chip";
import Stack from "@mui/material/Stack";
import Tooltip from "@mui/material/Tooltip";
import Typography from "@mui/material/Typography";
import { alpha } from "@mui/material/styles";

import { monoFont } from "../theme";
import type { Info, StreamStatus } from "../types";

const STATUS_LABEL: Record<StreamStatus, string> = {
  connecting: "connecting",
  live: "live",
  reconnecting: "reconnecting",
};

function StatusDot({ status }: { status: StreamStatus }) {
  const color = status === "live" ? "success.main" : "warning.main";
  return (
    <Stack direction="row" spacing={0.75} sx={{ alignItems: "center" }} aria-label={`event stream ${STATUS_LABEL[status]}`} data-testid="stream-status">
      <Box sx={{ width: 8, height: 8, borderRadius: "50%", bgcolor: color, boxShadow: (t) => `0 0 0 3px ${alpha(t.palette.success.main, status === "live" ? 0.15 : 0)}` }} />
      <Typography variant="caption" color="text.secondary">
        {STATUS_LABEL[status]}
      </Typography>
    </Stack>
  );
}

export function Header({ info, status }: { info: Info | null; status: StreamStatus }) {
  return (
    <Box
      component="header"
      sx={{ display: "flex", alignItems: "center", gap: 2, px: 2.5, py: 1.5, borderBottom: 1, borderColor: "divider", flexWrap: "wrap" }}
    >
      <Box
        sx={(t) => ({
          width: 36,
          height: 36,
          borderRadius: 2,
          display: "grid",
          placeItems: "center",
          color: "primary.main",
          bgcolor: alpha(t.palette.primary.main, 0.1),
          border: `1px solid ${alpha(t.palette.primary.main, 0.3)}`,
        })}
      >
        <ShieldOutlinedIcon fontSize="small" />
      </Box>
      <Box sx={{ mr: "auto", minWidth: 0 }}>
        <Typography variant="h1">Agent Egress Gateway</Typography>
        <Typography variant="body2" color="text.secondary">
          Agent code runs in a sandbox with no network and no secrets. Every request it makes goes through the gateway.
        </Typography>
      </Box>
      <Stack direction="row" spacing={1} useFlexGap sx={{ alignItems: "center", flexWrap: "wrap" }}>
        <Typography variant="overline" color="text.secondary" sx={{ fontSize: "0.65rem" }}>
          Allowlist
        </Typography>
        {info?.upstreams.map((upstream) => (
          <Tooltip key={upstream.host} title={upstream.description}>
            <Chip size="small" variant="outlined" label={upstream.host} sx={{ fontFamily: monoFont }} />
          </Tooltip>
        ))}
        {info && (
          <Tooltip title="How the agent loop runs. Set with AGENT_RUNTIME.">
            <Chip
              size="small"
              color="secondary"
              variant="outlined"
              label={info.runtime === "langgraph" ? "LangGraph" : "built-in loop"}
              sx={{ ml: 1 }}
            />
          </Tooltip>
        )}
        <Chip
          size="small"
          color="secondary"
          variant="outlined"
          label={info ? (info.offline ? "scripted model" : info.model) : "model"}
        />
        <StatusDot status={status} />
      </Stack>
    </Box>
  );
}
