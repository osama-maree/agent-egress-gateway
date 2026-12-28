export class ChatPanel {
  ask(suggestion: string) {
    cy.contains("button", suggestion).click();
  }

  /** The agent runs real code, so an answer can take a while. */
  shouldShow(text: string) {
    cy.contains(text, { timeout: 60000 });
  }

  /** The script succeeded and printed every one of these lines. */
  shouldHaveOutput(...lines: string[]) {
    cy.contains("exit 0");
    lines.forEach((line) => cy.get('[aria-label="output"]').should("contain", line));
  }
}
