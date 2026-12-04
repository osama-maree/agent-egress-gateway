import SatelliteAltOutlinedIcon from "@mui/icons-material/SatelliteAltOutlined";
import Box from "@mui/material/Box";
import Button from "@mui/material/Button";
import Chip from "@mui/material/Chip";
import Paper from "@mui/material/Paper";
import Stack from "@mui/material/Stack";
import Typography from "@mui/material/Typography";

import type { EgressEvent } from "../types";
import { EgressEntry } from "./EgressEntry";
import { PanelHeader } from "./PanelHeader";

export function EgressLog({ events, onClear }: { events: EgressEvent[]; onClear: () => void }) {
  const forwarded = events.filter((event) => event.outcome === "forwarded").length;
  const blocked = events.filter((event) => event.outcome === "blocked").length;
  const errors = events.filter((event) => event.outcome === "error").length;

  return (
    <Paper component="section" aria-label="Egress log" sx={{ display: "flex", flexDirection: "column", minHeight: 0 }}>
      <PanelHeader
        title="Egress log"
        subtitle="Every request that left the sandbox, as sent and as forwarded"
        actions={
          <Stack direction="row" spacing={1} sx={{ alignItems: "center" }}>
            <Chip size="small" variant="outlined" color="success" label={`${forwarded} forwarded`} />
            <Chip size="small" variant="outlined" color="error" label={`${blocked} blocked`} />
            {errors > 0 && <Chip size="small" variant="outlined" color="warning" label={`${errors} errors`} />}
            <Button size="small" onClick={onClear} disabled={events.length === 0} sx={{ ml: 0.5 }}>
              Clear
            </Button>
          </Stack>
        }
      />
      <Box sx={{ flex: 1, minHeight: 0, overflowY: "auto", p: 1.5 }}>
        {events.length === 0 ? (
          <Box sx={{ height: "100%", display: "grid", placeItems: "center", textAlign: "center", color: "text.secondary", py: 6 }}>
            <Box>
              <SatelliteAltOutlinedIcon sx={{ fontSize: 36, mb: 1, opacity: 0.6 }} />
              <Typography variant="body2">No requests yet.</Typography>
              <Typography variant="caption">Anything the sandbox sends over the network will appear here.</Typography>
            </Box>
          </Box>
        ) : (
          <Stack component="ol" spacing={1} sx={{ m: 0, p: 0 }}>
            {events.map((event, index) => (
              <EgressEntry key={event.id} event={event} defaultOpen={index === 0 && event.outcome !== "forwarded"} />
            ))}
          </Stack>
        )}
      </Box>
    </Paper>
  );
}
