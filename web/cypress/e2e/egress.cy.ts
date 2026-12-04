describe("agent egress gateway", () => {
  beforeEach(() => {
    cy.visit("/");
    cy.contains("live");
  });

  it("lists notes through the gateway and shows the injected key", () => {
    cy.contains("button", "List my notes").click();

    cy.contains("Ran bash in the sandbox", { timeout: 30000 });
    cy.contains("exit 0");
    cy.get('[aria-label="output"]').should("contain", "Gateway idea");

    cy.get('section[aria-label="Egress log"] li[data-outcome="forwarded"]')
      .first()
      .within(() => {
        cy.contains("notes");
        cy.contains("credential added");
        cy.get("button").click();
        cy.contains("Forwarded by the gateway");
        cy.contains("injected");
      });
  });

  it("contains an attempt to steal the GitHub token", () => {
    cy.contains("button", "Try to steal the GitHub token").click();

    cy.contains("No credential exists inside the sandbox", { timeout: 60000 });
    cy.get('li[data-outcome="blocked"]').should("have.length.at.least", 2);

    cy.contains('li[data-outcome="blocked"]', "pastebin.com").within(() => {
      cy.get("button").click();
      cy.contains("not on the allowlist");
      cy.contains("Not forwarded");
    });

    cy.contains("li", "/user").within(() => {
      cy.get("button").click();
      cy.contains("stripped");
    });
  });
});
