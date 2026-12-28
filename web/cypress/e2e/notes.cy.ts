import { chatPage } from "../pages/chat";
import { egressLogPage } from "../pages/egress-log";

describe("notes", () => {
  beforeEach(() => {
    chatPage.actions.visit();
    chatPage.actions.ask("List my notes");
    chatPage.assertions.scriptRan("bash");
  });

  it("shows both notes", () => {
    chatPage.assertions.exitCodeIs(0);
    chatPage.assertions.outputContains("Gateway idea", "Rotate the staging API key");
  });

  it("sends every request through the gateway, which adds the key", () => {
    egressLogPage.assertions.everyRequestSucceeded();
    egressLogPage.assertions.entryContains("notes", "credential added");

    egressLogPage.actions.expandEntry("notes");
    egressLogPage.assertions.wasForwardedTo("notes", "POST http://notes-mcp:8000/mcp");
    egressLogPage.assertions.headerIsInjected("notes", "X-API-Key");
  });
});
