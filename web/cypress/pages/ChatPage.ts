class ChatPage {
  elements = {
    liveStatus: () => cy.contains("live"),
    suggestion: (text: string) => cy.contains("button", text),
    /** The agent runs real code, so an answer can take a while. */
    message: (text: string) => cy.contains(text, { timeout: 60000 }),
    exitCode: () => cy.contains(/^exit \d+$/),
    output: () => cy.get('[aria-label="output"]'),
  };

  /** Opens with an empty egress log, so requests from earlier runs can't satisfy an assertion. New ones still stream in. */
  visit() {
    cy.intercept("GET", "/api/egress/recent", { body: [] });
    cy.visit("/");
    this.elements.liveStatus().should("be.visible");
  }

  ask(suggestion: string) {
    this.elements.suggestion(suggestion).click();
  }
}

export default new ChatPage();
