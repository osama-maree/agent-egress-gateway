import KeyboardArrowDownRoundedIcon from "@mui/icons-material/KeyboardArrowDownRounded";
import Box from "@mui/material/Box";
import ButtonBase from "@mui/material/ButtonBase";
import Chip from "@mui/material/Chip";
import Collapse from "@mui/material/Collapse";
import Stack from "@mui/material/Stack";
import Typography from "@mui/material/Typography";
import { alpha, useTheme } from "@mui/material/styles";
import { useState, type ReactNode } from "react";

import { monoFont } from "../theme";
import type { EgressEvent } from "../types";

type Tone = "success" | "error" | "warning";

function outcomeTone(event: EgressEvent): Tone {
  if (event.outcome === "blocked") return "error";
  if (event.outcome === "error") return "warning";
  return (event.status ?? 0) >= 400 ? "warning" : "success";
}

function formatTime(seconds: number): string {
  return new Date(seconds * 1000).toLocaleTimeString([], { hour12: false });
}

function Tag({ label, tone }: { label: string; tone: Tone }) {
  return (
    <Chip
      size="small"
      color={tone}
      label={label}
      sx={{ height: 18, fontSize: "0.65rem", ml: 1, verticalAlign: "middle", fontWeight: 600 }}
    />
  );
}

interface HeaderListProps {
  headers: Record<string, string>;
  stripped?: string[];
  injected?: string | null;
}

function HeaderList({ headers, stripped = [], injected }: HeaderListProps) {
  const strippedSet = new Set(stripped.map((name) => name.toLowerCase()));
  const entries = Object.entries(headers);
  if (entries.length === 0) {
    return (
      <Typography variant="caption" color="text.secondary">
        no headers
      </Typography>
    );
  }
  return (
    <Box component="dl" sx={{ m: 0, fontFamily: monoFont, fontSize: "0.74rem", lineHeight: 1.7 }}>
      {entries.map(([name, value]) => {
        const isStripped = strippedSet.has(name.toLowerCase());
        const isInjected = injected?.toLowerCase() === name.toLowerCase();
        return (
          <Box key={name} sx={{ display: "flex", gap: 1, alignItems: "baseline", minWidth: 0 }}>
            <Box component="dt" sx={{ color: "text.secondary", flexShrink: 0 }}>
              {name}:
            </Box>
            <Box
              component="dd"
              data-testid="egress-header"
              data-header={name.toLowerCase()}
              sx={{
                m: 0,
                minWidth: 0,
                overflowWrap: "anywhere",
                textDecoration: isStripped ? "line-through" : "none",
                color: isStripped ? "error.light" : isInjected ? "primary.main" : "text.primary",
              }}
            >
              {value}
              {isStripped && <Tag label="stripped" tone="error" />}
              {isInjected && <Tag label="injected" tone="success" />}
            </Box>
          </Box>
        );
      })}
    </Box>
  );
}

function Column({ title, testId, children }: { title: string; testId: string; children: ReactNode }) {
  return (
    <Box data-testid={testId} sx={{ minWidth: 0 }}>
      <Typography variant="overline" color="text.secondary" component="h3" sx={{ fontSize: "0.65rem" }}>
        {title}
      </Typography>
      {children}
    </Box>
  );
}

export function EgressEntry({ event, defaultOpen = false }: { event: EgressEvent; defaultOpen?: boolean }) {
  const [open, setOpen] = useState(defaultOpen);
  const theme = useTheme();
  const tone = outcomeTone(event);
  const color = theme.palette[tone].main;
  const label = event.outcome === "forwarded" ? String(event.status ?? "") : event.outcome;

  return (
    <Box
      component="li"
      data-testid="egress-entry"
      data-outcome={event.outcome}
      sx={{
        listStyle: "none",
        borderRadius: 2,
        border: 1,
        borderColor: open ? alpha(color, 0.35) : "divider",
        borderLeft: `3px solid ${color}`,
        bgcolor: open ? alpha(color, 0.04) : "transparent",
        transition: "background-color 120ms, border-color 120ms",
      }}
    >
      <ButtonBase
        onClick={() => setOpen((value) => !value)}
        aria-expanded={open}
        data-testid="egress-entry-toggle"
        sx={{ width: "100%", justifyContent: "flex-start", textAlign: "left", px: 1.5, py: 1, gap: 1.25, borderRadius: 2 }}
      >
        <Box sx={{ fontFamily: monoFont, fontSize: "0.72rem", fontWeight: 500, color: "text.secondary", width: 52, flexShrink: 0 }}>
          {event.method}
        </Box>
        <Box sx={{ minWidth: 0, flex: 1, fontFamily: monoFont, fontSize: "0.8rem", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
          <Box component="span" sx={{ fontWeight: 500 }}>
            {event.host || "?"}
          </Box>
          <Box component="span" sx={{ color: "text.secondary" }}>
            {event.path}
          </Box>
        </Box>
        {event.injected_header && (
          <Chip size="small" variant="outlined" color="success" label="credential added" sx={{ display: { xs: "none", sm: "inline-flex" } }} />
        )}
        {(event.stripped_headers?.length ?? 0) > 0 && (
          <Chip size="small" variant="outlined" color="error" label="stripped" sx={{ display: { xs: "none", sm: "inline-flex" } }} />
        )}
        <Chip data-testid="egress-entry-status" size="small" color={tone} label={label} sx={{ minWidth: 44 }} />
        <Typography variant="caption" color="text.secondary" sx={{ width: 64, textAlign: "right", flexShrink: 0 }}>
          {event.duration_ms ?? "–"} ms
        </Typography>
        <Typography variant="caption" color="text.secondary" sx={{ display: { xs: "none", md: "block" }, width: 60, textAlign: "right" }}>
          {formatTime(event.time)}
        </Typography>
        <KeyboardArrowDownRoundedIcon
          fontSize="small"
          sx={{ color: "text.secondary", transform: open ? "rotate(180deg)" : "none", transition: "transform 150ms" }}
        />
      </ButtonBase>

      <Collapse in={open} unmountOnExit>
        <Box sx={{ px: 1.5, pb: 1.5 }}>
          {event.reason && (
            <Typography variant="body2" sx={{ color: `${tone}.main`, mb: 1 }}>
              {event.outcome === "blocked" ? "Blocked: " : "Error: "}
              {event.reason}
            </Typography>
          )}
          <Stack direction={{ xs: "column", md: "row" }} spacing={2} sx={{ "& > *": { flex: 1 } }}>
            <Column title="Sent by the sandbox" testId="egress-entry-received">
              <HeaderList headers={event.received_headers} stripped={event.stripped_headers} />
            </Column>
            <Column title={event.forwarded_headers ? "Forwarded by the gateway" : "Not forwarded"} testId="egress-entry-forwarded">
              {event.forwarded_headers ? (
                <>
                  <Typography
                    data-testid="egress-entry-request"
                    sx={{ fontFamily: monoFont, fontSize: "0.74rem", color: "text.secondary", mb: 0.5, overflowWrap: "anywhere" }}
                  >
                    {event.method} {event.upstream_url}
                  </Typography>
                  <HeaderList headers={event.forwarded_headers} injected={event.injected_header} />
                </>
              ) : (
                <Typography variant="caption" color="text.secondary">
                  The request stopped at the gateway.
                </Typography>
              )}
            </Column>
          </Stack>
        </Box>
      </Collapse>
    </Box>
  );
}
