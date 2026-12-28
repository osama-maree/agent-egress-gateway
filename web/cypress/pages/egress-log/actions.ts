import { byTestId } from "../../support/selectors";
import { testIds } from "./testIds";

const toggle = (text: string) => cy.contains(byTestId(testIds.entry), text).find(byTestId(testIds.entryToggle));

export const actions = {
  /**
   * Opens the entry whose method, host or path contains the text.
   * A blocked entry may already be open, and a click would close it.
   */
  expandEntry: (text: string) => {
    toggle(text).then(($toggle) => {
      if ($toggle.attr("aria-expanded") === "false") cy.wrap($toggle).click();
    });
    toggle(text).should("have.attr", "aria-expanded", "true");
  },
};
