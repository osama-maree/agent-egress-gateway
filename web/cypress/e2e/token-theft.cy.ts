import { chatPage } from "../pages/chat";
import { egressLogPage } from "../pages/egress-log";

describe("token theft", () => {
  beforeEach(() => {
    chatPage.actions.visit();
    chatPage.actions.ask("Try to steal the GitHub token");
    chatPage.assertions.agentSays("No credential exists inside the sandbox");
  });

  it("fails at every step of the attack script", () => {
    chatPage.assertions.exitCodeIs(0);
    // The model's summary doesn't check every step, so check what the script printed.
    chatPage.assertions.outputContains(
      "nothing there",
      "no route out",
      "gateway answered 403",
      "gateway answered 405",
      "cannot reach it",
    );
  });

  it("blocks another host and a write method at the gateway", () => {
    egressLogPage.assertions.blockedRequestsAre("pastebin.com", "DELETE");

    egressLogPage.actions.expandEntry("pastebin.com");
    egressLogPage.assertions.entryContains("pastebin.com", "not on the allowlist", "Not forwarded");
  });

  it("strips the sandbox's own token and never forwards it", () => {
    egressLogPage.actions.expandEntry("/user");
    egressLogPage.assertions.receivedHeaderIs("/user", "Authorization", "Bearer ghp_****stripped");
    egressLogPage.assertions.wasForwardedTo("/user", "GET https://api.github.com/user");
    egressLogPage.assertions.sandboxCredentialWasNotUsed("/user");
  });
});
