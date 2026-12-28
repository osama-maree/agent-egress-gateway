import { chatPage } from "../pages/chat";
import { egressLogPage } from "../pages/egress-log";

describe("notes", () => {
  beforeEach(() => {
    chatPage.actions.visit();
    chatPage.actions.ask("List my notes");
    chatPage.assertions.scriptRan("bash");
  });

  it("lists notes through the gateway and shows the injected key", () => {
    chatPage.assertions.exitCodeIs(0);
    chatPage.assertions.outputContains("Gateway idea");

    egressLogPage.assertions.latestForwardedContains("notes", "credential added");
    egressLogPage.actions.toggleEntry("notes");
    egressLogPage.assertions.entryContains("notes", "Forwarded by the gateway", "injected");
  });
});
