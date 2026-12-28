import { EgressEntry } from "./EgressEntry";

const ENTRY = 'section[aria-label="Egress log"] li';
const BLOCKED = `${ENTRY}[data-outcome="blocked"]`;

export class EgressLog {
  latest() {
    return new EgressEntry(() => cy.get(ENTRY).first());
  }

  /** The entry whose method, host or path contains the text. */
  entry(text: string) {
    return new EgressEntry(() => cy.contains(ENTRY, text));
  }

  shouldHaveBlocked(...requests: string[]) {
    cy.get(BLOCKED).should("have.length", requests.length);
    requests.forEach((request) => cy.contains(BLOCKED, request));
  }

  shouldHaveOnlySuccessfulRequests() {
    cy.get(ENTRY).each(($entry) => {
      cy.wrap($entry).should("have.attr", "data-outcome", "forwarded");
      cy.wrap($entry).contains(/^2\d\d$/);
    });
  }
}
