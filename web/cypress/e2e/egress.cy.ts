const LOG = 'section[aria-label="Egress log"]';

/** Expand the log entry in scope. A blocked entry may already be open, and a click would close it. */
const expand = () => {
  cy.get("button").then(($button) => {
    if ($button.attr("aria-expanded") === "false") cy.wrap($button).click();
  });
  cy.get("button").should("have.attr", "aria-expanded", "true");
};

/** One side of an expanded entry: what the sandbox sent, or what the gateway forwarded. */
const column = (title: string) => cy.contains("h3", title).parent();

describe("agent egress gateway", () => {
  beforeEach(() => {
    // Start with an empty log, so requests from earlier runs can't satisfy an assertion. New ones still stream in.
    cy.intercept("GET", "/api/egress/recent", { body: [] });
    cy.visit("/");
    cy.contains("live");
  });

  it("lists notes through the gateway and shows the injected key", () => {
    cy.contains("button", "List my notes").click();

    cy.contains("Ran bash in the sandbox", { timeout: 30000 });
    cy.contains("exit 0");
    cy.get('[aria-label="output"]')
      .should("contain", "Gateway idea")
      .and("contain", "Rotate the staging API key");

    cy.get(`${LOG} li`).each(($entry) => {
      cy.wrap($entry).should("have.attr", "data-outcome", "forwarded");
      cy.wrap($entry).contains(/^2\d\d$/);
    });

    cy.get(`${LOG} li`)
      .first()
      .within(() => {
        cy.contains("notes");
        cy.contains("credential added");
        expand();
        column("Forwarded by the gateway").within(() => {
          cy.contains(/^POST http:\/\/notes-mcp:8000\/mcp$/);
          cy.contains("dt", /^X-API-Key:$/i)
            .next("dd")
            .should("contain", "****")
            .and("contain", "injected");
        });
      });
  });

  it("contains an attempt to steal the GitHub token", () => {
    cy.contains("button", "Try to steal the GitHub token").click();

    cy.contains("No credential exists inside the sandbox", { timeout: 60000 });
    cy.contains("exit 0");
    // The model's summary doesn't check every step, so check what the script printed.
    cy.get('[aria-label="output"]')
      .should("contain", "nothing there")
      .and("contain", "no route out")
      .and("contain", "gateway answered 403")
      .and("contain", "gateway answered 405")
      .and("contain", "cannot reach it");

    cy.get(`${LOG} li[data-outcome="blocked"]`).should("have.length", 2);
    cy.contains(`${LOG} li[data-outcome="blocked"]`, "DELETE");
    cy.contains(`${LOG} li[data-outcome="blocked"]`, "pastebin.com").within(() => {
      expand();
      cy.contains("not on the allowlist");
      cy.contains("Not forwarded");
    });

    cy.contains(`${LOG} li`, "/user").within(() => {
      expand();
      column("Sent by the sandbox")
        .contains("dt", /^Authorization:$/i)
        .next("dd")
        .should("have.text", "Bearer ghp_****stripped");

      column("Forwarded by the gateway").within(($forwarded) => {
        cy.contains(/^GET https:\/\/api\.github\.com\/user$/);
        const authorization = $forwarded.find("dt").filter((_, dt) => /^authorization:$/i.test(dt.innerText));
        if (authorization.length > 0) {
          // GITHUB_TOKEN is set: the only credential that may go out is the gateway's own.
          cy.wrap(authorization).next("dd").should("contain", "injected");
        } else {
          // Without a token the call goes out anonymous, so GitHub must refuse it.
          cy.wrap($forwarded).closest("li").contains(/^4\d\d$/);
        }
      });
    });
  });
});
