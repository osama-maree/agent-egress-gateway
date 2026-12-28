import { byTestId } from "../../support/selectors";
import { testIds } from "./testIds";

const ENTRY = byTestId(testIds.entry);
const BLOCKED = `${ENTRY}[data-outcome="blocked"]`;

const entry = (text: string) => cy.contains(ENTRY, text);
const headerSelector = (side: "received" | "forwarded", name: string) =>
  `${byTestId(testIds[side])} ${byTestId(testIds.header)}[data-header="${name.toLowerCase()}"]`;

const headerIsInjected = (text: string, name: string) =>
  entry(text).find(headerSelector("forwarded", name)).should("contain", "****").and("contain", "injected");

export const assertions = {
  everyRequestSucceeded: () =>
    cy.get(ENTRY).each(($entry) => {
      cy.wrap($entry).should("have.attr", "data-outcome", "forwarded");
      cy.wrap($entry).find(byTestId(testIds.status)).invoke("text").should("match", /^2\d\d$/);
    }),

  blockedRequestsAre: (...requests: string[]) => {
    cy.get(BLOCKED).should("have.length", requests.length);
    requests.forEach((request) => cy.contains(BLOCKED, request).should("exist"));
  },

  entryContains: (text: string, ...details: string[]) =>
    details.forEach((detail) => entry(text).should("contain", detail)),

  // The assertions below need the entry expanded.

  wasForwardedTo: (text: string, request: string) =>
    entry(text).find(byTestId(testIds.request)).should("have.text", request),

  receivedHeaderIs: (text: string, name: string, value: string) =>
    entry(text).find(headerSelector("received", name)).should("have.text", value),

  /** The gateway added the header itself, and the log hides its value. */
  headerIsInjected,

  /**
   * The only credential that may go out is the gateway's own. Without a GITHUB_TOKEN on the gateway
   * the request goes out anonymous, so GitHub must refuse it.
   */
  sandboxCredentialWasNotUsed: (text: string) =>
    entry(text).then(($entry) => {
      if ($entry.find(headerSelector("forwarded", "Authorization")).length > 0) {
        headerIsInjected(text, "Authorization");
      } else {
        entry(text).find(byTestId(testIds.status)).invoke("text").should("match", /^4\d\d$/);
      }
    }),
};
