import Box from "@mui/material/Box";
import type { SxProps, Theme } from "@mui/material/styles";

import { monoFont } from "../theme";

interface Props {
  children: string;
  wrap?: boolean;
  maxHeight?: number;
  sx?: SxProps<Theme>;
  label?: string;
}

export function CodeBlock({ children, wrap = false, maxHeight = 280, sx, label }: Props) {
  return (
    <Box
      component="pre"
      aria-label={label}
      sx={[
        {
          m: 0,
          p: 1.25,
          fontFamily: monoFont,
          fontSize: "0.78rem",
          lineHeight: 1.6,
          color: "text.primary",
          bgcolor: "#0b1018",
          border: 1,
          borderColor: "divider",
          borderRadius: 1.5,
          overflow: "auto",
          maxHeight,
          whiteSpace: wrap ? "pre-wrap" : "pre",
          wordBreak: wrap ? "break-word" : "normal",
        },
        ...(Array.isArray(sx) ? sx : [sx]),
      ]}
    >
      {children}
    </Box>
  );
}
