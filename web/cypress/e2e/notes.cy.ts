import chatPage from "../pages/ChatPage";
import egressLogPage from "../pages/EgressLogPage";

describe("notes", () => {
  const { entries, entry, forwarded, forwardedEntries, header, request, status } = egressLogPage.elements;

  beforeEach(() => {
    chatPage.visit();
    chatPage.ask("List my notes");
    chatPage.elements.message("Ran bash in the sandbox").should("be.visible");
  });

  it("asking for the notes → shows both of them", () => {
    chatPage.elements.exitCode().should("have.text", "exit 0");
    chatPage.elements
      .output()
      .should("contain", "Gateway idea")
      .and("contain", "Rotate the staging API key");
  });

  it("asking for the notes → sends every request through the gateway successfully", () => {
    entries().each(($entry) => {
      cy.wrap($entry).should("have.attr", "data-outcome", "forwarded");
      status(cy.wrap($entry)).invoke("text").should("match", /^2\d\d$/);
    });
  });

  it("asking for the notes → the gateway adds the key", () => {
    forwardedEntries().first().should("contain", "credential added");

    egressLogPage.expand("notes");
    request(entry("notes")).should("have.text", "POST http://notes-mcp:8000/mcp");
    header(forwarded(entry("notes")), "X-API-Key").should("contain", "****").and("contain", "injected");
  });
});
