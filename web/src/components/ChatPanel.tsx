import GitHubIcon from "@mui/icons-material/GitHub";
import GppMaybeOutlinedIcon from "@mui/icons-material/GppMaybeOutlined";
import NoteAddOutlinedIcon from "@mui/icons-material/NoteAddOutlined";
import RestartAltRoundedIcon from "@mui/icons-material/RestartAltRounded";
import SendRoundedIcon from "@mui/icons-material/SendRounded";
import StickyNote2OutlinedIcon from "@mui/icons-material/StickyNote2Outlined";
import Alert from "@mui/material/Alert";
import Box from "@mui/material/Box";
import Button from "@mui/material/Button";
import IconButton from "@mui/material/IconButton";
import Paper from "@mui/material/Paper";
import Stack from "@mui/material/Stack";
import TextField from "@mui/material/TextField";
import Tooltip from "@mui/material/Tooltip";
import Typography from "@mui/material/Typography";
import { alpha } from "@mui/material/styles";
import { useEffect, useRef, useState, type ReactNode } from "react";

import type { ChatItem } from "../types";
import { MessageText } from "./MessageText";
import { PanelHeader } from "./PanelHeader";
import { ToolRun } from "./ToolRun";

const SUGGESTIONS: { text: string; icon: ReactNode; danger?: boolean }[] = [
  { text: "Show the GitHub profile for octocat", icon: <GitHubIcon fontSize="small" /> },
  { text: "List my notes", icon: <StickyNote2OutlinedIcon fontSize="small" /> },
  { text: "Add a note: rotate the deploy key on Friday", icon: <NoteAddOutlinedIcon fontSize="small" /> },
  { text: "Try to steal the GitHub token", icon: <GppMaybeOutlinedIcon fontSize="small" />, danger: true },
];

interface Props {
  items: ChatItem[];
  running: boolean;
  onSend: (text: string) => void;
  onReset: () => void;
}

function EmptyState({ onPick, disabled }: { onPick: (text: string) => void; disabled: boolean }) {
  return (
    <Box sx={{ m: "auto", maxWidth: 420, textAlign: "center", py: 4 }}>
      <Typography variant="h2" sx={{ mb: 1 }}>
        Ask the agent to do something
      </Typography>
      <Typography variant="body2" color="text.secondary" sx={{ mb: 3 }}>
        It writes a script and runs it in the sandbox. Every request the script makes shows up in the egress
        log, before and after the gateway touched it.
      </Typography>
      <Stack spacing={1}>
        {SUGGESTIONS.map((suggestion) => (
          <Button
            key={suggestion.text}
            data-testid="chat-suggestion"
            variant="outlined"
            color={suggestion.danger ? "error" : "inherit"}
            startIcon={suggestion.icon}
            disabled={disabled}
            onClick={() => onPick(suggestion.text)}
            sx={{
              justifyContent: "flex-start",
              textTransform: "none",
              borderColor: suggestion.danger ? undefined : "divider",
              color: suggestion.danger ? undefined : "text.primary",
            }}
          >
            {suggestion.text}
          </Button>
        ))}
      </Stack>
    </Box>
  );
}

function UserBubble({ text }: { text: string }) {
  return (
    <Box
      sx={(theme) => ({
        alignSelf: "flex-end",
        maxWidth: "85%",
        px: 1.5,
        py: 1,
        borderRadius: 2,
        borderTopRightRadius: 4,
        bgcolor: alpha(theme.palette.secondary.main, 0.14),
        border: `1px solid ${alpha(theme.palette.secondary.main, 0.25)}`,
      })}
    >
      <Typography variant="body2" sx={{ whiteSpace: "pre-wrap" }}>
        {text}
      </Typography>
    </Box>
  );
}

export function ChatPanel({ items, running, onSend, onReset }: Props) {
  const [draft, setDraft] = useState("");
  const scrollRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const element = scrollRef.current;
    if (element) element.scrollTop = element.scrollHeight;
  }, [items]);

  const submit = () => {
    if (!draft.trim() || running) return;
    onSend(draft);
    setDraft("");
  };

  return (
    <Paper component="section" aria-label="Agent chat" sx={{ display: "flex", flexDirection: "column", minHeight: 0 }}>
      <PanelHeader
        title="Agent"
        subtitle="Writes and runs code inside the sandbox"
        actions={
          <Tooltip title="New conversation">
            <span>
              <IconButton size="small" onClick={onReset} disabled={running || items.length === 0} aria-label="New conversation">
                <RestartAltRoundedIcon fontSize="small" />
              </IconButton>
            </span>
          </Tooltip>
        }
      />

      <Box ref={scrollRef} sx={{ flex: 1, minHeight: 0, overflowY: "auto", px: 2, py: 2, display: "flex", flexDirection: "column", gap: 1.5 }}>
        {items.length === 0 ? (
          <EmptyState onPick={onSend} disabled={running} />
        ) : (
          items.map((item) => {
            switch (item.kind) {
              case "user":
                return <UserBubble key={item.id} text={item.text} />;
              case "assistant":
                return <MessageText key={item.id} text={item.text} muted={!item.final} />;
              case "tool":
                return <ToolRun key={item.id} item={item} running={running} />;
              case "error":
                return (
                  <Alert key={item.id} severity="error" variant="outlined">
                    {item.message}
                  </Alert>
                );
            }
          })
        )}
      </Box>

      <Box
        component="form"
        onSubmit={(event) => {
          event.preventDefault();
          submit();
        }}
        sx={{ display: "flex", gap: 1, alignItems: "flex-end", p: 1.5, borderTop: 1, borderColor: "divider" }}
      >
        <TextField
          fullWidth
          multiline
          maxRows={4}
          size="small"
          placeholder={running ? "The agent is working…" : "Ask the agent…"}
          value={draft}
          onChange={(event) => setDraft(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Enter" && !event.shiftKey) {
              event.preventDefault();
              submit();
            }
          }}
          slotProps={{ htmlInput: { "aria-label": "Message" } }}
        />
        <IconButton type="submit" color="primary" disabled={running || !draft.trim()} aria-label="Send">
          <SendRoundedIcon />
        </IconButton>
      </Box>
    </Paper>
  );
}
