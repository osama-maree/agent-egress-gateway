import { byTestId } from "../../support/selectors";
import { testIds } from "./testIds";

export const actions = {
  visit: () => {
    cy.visit("/");
    cy.get(byTestId(testIds.streamStatus)).should("have.text", "live");
  },

  ask: (suggestion: string) => cy.contains(byTestId(testIds.suggestion), suggestion).click(),
};
