import { byTestId } from "../../support/selectors";
import { testIds } from "./testIds";

export const actions = {
  /** Clicks the entry whose method, host or path contains the text. */
  toggleEntry: (text: string) => cy.contains(byTestId(testIds.entry), text).find(byTestId(testIds.entryToggle)).click(),
};
