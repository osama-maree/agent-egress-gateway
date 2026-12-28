const ENTRY = 'section[aria-label="Egress log"] li';

class EgressLogPage {
  elements = {
    forwardedEntries: () => cy.get(`${ENTRY}[data-outcome="forwarded"]`),
    blockedEntries: () => cy.get(`${ENTRY}[data-outcome="blocked"]`),
    /** The entry whose method, host or path contains the text. */
    entry: (text: string) => cy.contains(ENTRY, text),
  };

  toggle(text: string) {
    this.elements.entry(text).find("button").click();
  }
}

export default new EgressLogPage();
