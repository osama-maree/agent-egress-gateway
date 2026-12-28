import { ChatPanel } from "./ChatPanel";
import { EgressLog } from "./EgressLog";

/** The whole screen: the chat on the left, the egress log on the right. */
export class AppPage {
  readonly chat = new ChatPanel();
  readonly log = new EgressLog();

  /** Opens with an empty log, so requests from earlier runs can't satisfy an assertion. New ones still stream in. */
  open() {
    cy.intercept("GET", "/api/egress/recent", { body: [] });
    cy.visit("/");
    cy.contains("live");
  }
}
