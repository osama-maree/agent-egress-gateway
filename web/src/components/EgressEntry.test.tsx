import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { renderWithTheme } from "../test/render";
import type { EgressEvent } from "../types";
import { EgressEntry } from "./EgressEntry";

const forwarded: EgressEvent = {
  id: "e1",
  time: 1_765_000_000,
  method: "GET",
  host: "github",
  path: "/user",
  outcome: "forwarded",
  status: 200,
  duration_ms: 182,
  received_headers: { Host: "github", Authorization: "Bearer ghp_****" },
  stripped_headers: ["Authorization"],
  injected_header: "Authorization",
  upstream_url: "https://api.github.com/user",
  forwarded_headers: { Accept: "application/vnd.github+json", Authorization: "Bearer ghp_****" },
};

const blocked: EgressEvent = {
  id: "e2",
  time: 1_765_000_001,
  method: "GET",
  host: "pastebin.com",
  path: "/",
  outcome: "blocked",
  status: 403,
  duration_ms: 1,
  reason: "host 'pastebin.com' is not on the allowlist",
  received_headers: { Host: "pastebin.com" },
};

describe("EgressEntry", () => {
  it("shows what the gateway stripped and what it injected", async () => {
    renderWithTheme(<EgressEntry event={forwarded} />);
    expect(screen.getByText("credential added")).toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { expanded: false }));

    const sent = screen.getByRole("heading", { name: "Sent by the sandbox" }).parentElement!;
    expect(within(sent).getByText("stripped")).toBeInTheDocument();

    const out = screen.getByRole("heading", { name: "Forwarded by the gateway" }).parentElement!;
    expect(within(out).getByText("injected")).toBeInTheDocument();
    expect(within(out).getByText("GET https://api.github.com/user")).toBeInTheDocument();
  });

  it("never renders more of a credential than the gateway sent", async () => {
    const { container } = renderWithTheme(<EgressEntry event={forwarded} defaultOpen />);
    expect(container.textContent).toContain("Bearer ghp_****");
    expect(container.textContent).not.toMatch(/ghp_[A-Za-z0-9]{5,}/);
  });

  it("explains why a request was blocked", () => {
    renderWithTheme(<EgressEntry event={blocked} defaultOpen />);
    expect(screen.getByText(/not on the allowlist/)).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Not forwarded" })).toBeInTheDocument();
    expect(screen.getByText("blocked")).toBeInTheDocument();
  });
});
