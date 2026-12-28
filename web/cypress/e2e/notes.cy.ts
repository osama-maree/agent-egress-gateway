import chatPage from "../pages/ChatPage";
import egressLogPage from "../pages/EgressLogPage";

describe("notes", () => {
  beforeEach(() => {
    chatPage.visit();
    chatPage.ask("List my notes");
    chatPage.elements.message("Ran bash in the sandbox").should("be.visible");
  });

  it("lists notes through the gateway and shows the injected key", () => {
    chatPage.elements.exitCode().should("have.text", "exit 0");
    chatPage.elements.output().should("contain", "Gateway idea");

    egressLogPage.elements.forwardedEntries().first().should("contain", "notes").and("contain", "credential added");
    egressLogPage.toggle("notes");
    egressLogPage.elements.entry("notes").should("contain", "Forwarded by the gateway").and("contain", "injected");
  });
});
