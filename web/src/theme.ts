import { alpha, createTheme } from "@mui/material/styles";

export const monoFont = "'IBM Plex Mono', ui-monospace, SFMono-Regular, Menlo, Consolas, monospace";

const colors = {
  background: "#0a0e15",
  panel: "#10161f",
  raised: "#151d29",
  line: "rgba(148, 163, 184, 0.14)",
  text: "#e2e8f0",
  muted: "#8b98ab",
  teal: "#5eead4",
  indigo: "#a5b4fc",
  red: "#f87171",
  amber: "#fbbf24",
};

export const theme = createTheme({
  palette: {
    mode: "dark",
    background: { default: colors.background, paper: colors.panel },
    primary: { main: colors.teal },
    secondary: { main: colors.indigo },
    success: { main: colors.teal },
    error: { main: colors.red },
    warning: { main: colors.amber },
    text: { primary: colors.text, secondary: colors.muted },
    divider: colors.line,
  },
  shape: { borderRadius: 10 },
  typography: {
    fontFamily: "'IBM Plex Sans', system-ui, -apple-system, 'Segoe UI', sans-serif",
    h1: { fontSize: "1.05rem", fontWeight: 600, letterSpacing: "0.01em" },
    h2: { fontSize: "0.95rem", fontWeight: 600 },
    body2: { lineHeight: 1.55 },
    overline: { fontWeight: 600, letterSpacing: "0.08em", lineHeight: 1.6 },
  },
  components: {
    MuiCssBaseline: {
      styleOverrides: {
        body: { backgroundColor: colors.background },
        "::selection": { backgroundColor: alpha(colors.teal, 0.3) },
      },
    },
    MuiPaper: {
      styleOverrides: {
        root: { backgroundImage: "none", border: `1px solid ${colors.line}` },
      },
    },
    MuiChip: {
      styleOverrides: {
        root: { fontWeight: 500 },
        sizeSmall: { height: 22, fontSize: "0.72rem" },
      },
    },
    MuiTooltip: {
      styleOverrides: {
        tooltip: { backgroundColor: colors.raised, border: `1px solid ${colors.line}`, fontSize: "0.75rem" },
      },
    },
  },
});

export const surface = { raised: colors.raised, line: colors.line };
