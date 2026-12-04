import Box from "@mui/material/Box";

import { ChatPanel } from "./components/ChatPanel";
import { EgressLog } from "./components/EgressLog";
import { Header } from "./components/Header";
import { useChat } from "./hooks/useChat";
import { useEgress } from "./hooks/useEgress";
import { useInfo } from "./hooks/useInfo";

export default function App() {
  const info = useInfo();
  const chat = useChat();
  const egress = useEgress();

  return (
    <Box sx={{ height: { md: "100vh" }, minHeight: "100vh", display: "flex", flexDirection: "column" }}>
      <Header info={info} status={egress.status} />
      <Box
        component="main"
        sx={{
          flex: 1,
          minHeight: 0,
          display: "grid",
          gridTemplateColumns: { xs: "1fr", md: "minmax(360px, 5fr) 7fr" },
          gridTemplateRows: { xs: "minmax(560px, 75vh) minmax(480px, 70vh)", md: "minmax(0, 1fr)" },
          gap: 2,
          p: 2,
        }}
      >
        <ChatPanel items={chat.items} running={chat.running} onSend={chat.send} onReset={chat.reset} />
        <EgressLog events={egress.events} onClear={egress.clear} />
      </Box>
    </Box>
  );
}
