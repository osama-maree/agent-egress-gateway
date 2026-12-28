const ENTRY = 'section[aria-label="Egress log"] li';

type Entry = Cypress.Chainable<JQuery<HTMLElement>>;

class EgressLogPage {
  elements = {
    entries: () => cy.get(ENTRY),
    forwardedEntries: () => cy.get(`${ENTRY}[data-outcome="forwarded"]`),
    blockedEntries: () => cy.get(`${ENTRY}[data-outcome="blocked"]`),
    /** The entry whose method, host or path contains the text. */
    entry: (text: string) => cy.contains(ENTRY, text),

    // Parts of one entry. The request and the headers show once it is expanded.
    toggle: (entry: Entry) => entry.find("button"),
    status: (entry: Entry) => entry.contains(/^\d{3}$/),
    received: (entry: Entry) => entry.contains("h3", "Sent by the sandbox").parent(),
    forwarded: (entry: Entry) => entry.contains("h3", "Forwarded by the gateway").parent(),
    request: (entry: Entry) => this.elements.forwarded(entry).find("p"),
    /** A header's value, with its "stripped" or "injected" tag. */
    header: (column: Entry, name: string) => column.contains("dt", new RegExp(`^${name}:$`, "i")).next("dd"),
  };

  /** A blocked entry may already be open, and a click would close it. */
  expand(text: string) {
    const toggle = () => this.elements.toggle(this.elements.entry(text));
    toggle().then(($toggle) => {
      if ($toggle.attr("aria-expanded") === "false") cy.wrap($toggle).click();
    });
    toggle().should("have.attr", "aria-expanded", "true");
  }
}

export default new EgressLogPage();
