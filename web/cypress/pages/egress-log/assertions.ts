import { byTestId } from "../../support/selectors";
import { testIds } from "./testIds";

type Outcome = "forwarded" | "blocked" | "error";

const entries = (outcome: Outcome) => cy.get(`${byTestId(testIds.entry)}[data-outcome="${outcome}"]`);
const entry = (text: string) => cy.contains(byTestId(testIds.entry), text);

export const assertions = {
  latestForwardedContains: (...texts: string[]) =>
    texts.forEach((text) => entries("forwarded").first().should("contain", text)),

  blockedAtLeast: (count: number) => entries("blocked").should("have.length.at.least", count),

  entryHasOutcome: (text: string, outcome: Outcome) => entry(text).should("have.attr", "data-outcome", outcome),

  entryContains: (text: string, ...details: string[]) =>
    details.forEach((detail) => entry(text).should("contain", detail)),
};
