import { byTestId } from "../../support/selectors";
import { testIds } from "./testIds";

export const actions = {
  /** Opens with an empty egress log, so requests from earlier runs can't satisfy an assertion. New ones still stream in. */
  visit: () => {
    cy.intercept("GET", "/api/egress/recent", { body: [] });
    cy.visit("/");
    cy.get(byTestId(testIds.streamStatus)).should("have.text", "live");
  },

  ask: (suggestion: string) => cy.contains(byTestId(testIds.suggestion), suggestion).click(),
};
