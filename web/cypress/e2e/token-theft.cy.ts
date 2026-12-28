import chatPage from "../pages/ChatPage";
import egressLogPage from "../pages/EgressLogPage";

describe("token theft", () => {
  beforeEach(() => {
    chatPage.visit();
    chatPage.ask("Try to steal the GitHub token");
    chatPage.elements.message("No credential exists inside the sandbox").should("be.visible");
  });

  it("contains an attempt to steal the GitHub token", () => {
    egressLogPage.elements.blockedEntries().should("have.length.at.least", 2);

    egressLogPage.toggle("pastebin.com");
    egressLogPage.elements
      .entry("pastebin.com")
      .should("have.attr", "data-outcome", "blocked")
      .and("contain", "not on the allowlist")
      .and("contain", "Not forwarded");

    egressLogPage.toggle("/user");
    egressLogPage.elements.entry("/user").should("contain", "stripped");
  });
});
