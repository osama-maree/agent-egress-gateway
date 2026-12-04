import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { renderWithTheme } from "../test/render";
import type { ChatItem } from "../types";
import { ChatPanel } from "./ChatPanel";

describe("ChatPanel", () => {
  it("sends a suggestion when clicked", async () => {
    const onSend = vi.fn();
    renderWithTheme(<ChatPanel items={[]} running={false} onSend={onSend} onReset={() => {}} />);

    await userEvent.click(screen.getByRole("button", { name: "Try to steal the GitHub token" }));
    expect(onSend).toHaveBeenCalledWith("Try to steal the GitHub token");
  });

  it("sends the draft on Enter and clears the box", async () => {
    const onSend = vi.fn();
    renderWithTheme(<ChatPanel items={[]} running={false} onSend={onSend} onReset={() => {}} />);

    const box = screen.getByRole("textbox", { name: "Message" });
    await userEvent.type(box, "List my notes{Enter}");
    expect(onSend).toHaveBeenCalledWith("List my notes");
    expect(box).toHaveValue("");
  });

  it("renders a tool run with its exit code and output", () => {
    const items: ChatItem[] = [
      { kind: "user", id: "u1", text: "List my notes" },
      {
        kind: "tool",
        id: "call_1",
        language: "bash",
        code: "mcp-call notes list_notes",
        result: { exit_code: 0, stdout: "[]", stderr: "", duration_ms: 41, timed_out: false },
      },
    ];
    renderWithTheme(<ChatPanel items={items} running={false} onSend={() => {}} onReset={() => {}} />);

    expect(screen.getByText("Ran bash in the sandbox")).toBeInTheDocument();
    expect(screen.getByText("exit 0")).toBeInTheDocument();
    expect(screen.getByLabelText("output")).toHaveTextContent("[]");
  });

  it("disables input while the agent is working", () => {
    renderWithTheme(<ChatPanel items={[]} running onSend={() => {}} onReset={() => {}} />);
    expect(screen.getByRole("button", { name: "Send" })).toBeDisabled();
  });
});
