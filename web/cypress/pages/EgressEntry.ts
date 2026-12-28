/** One request in the egress log. */
export class EgressEntry {
  constructor(private readonly root: () => Cypress.Chainable<JQuery<HTMLElement>>) {}

  /** A blocked entry may already be open, and a click would close it. */
  expand() {
    this.root()
      .find("button")
      .then(($button) => {
        if ($button.attr("aria-expanded") === "false") cy.wrap($button).click();
      });
    this.root().find("button").should("have.attr", "aria-expanded", "true");
    return this;
  }

  shouldShow(text: string | RegExp) {
    this.root().contains(text);
    return this;
  }

  shouldHaveBeenForwardedTo(method: string, url: string) {
    this.forwarded().contains("p", `${method} ${url}`).should("have.text", `${method} ${url}`);
    return this;
  }

  shouldHaveReceived(header: string, value: string) {
    this.header(this.received(), header).should("have.text", value);
    return this;
  }

  /** The gateway added the header itself, and the log hides its value. */
  shouldHaveInjected(header: string) {
    this.header(this.forwarded(), header).should("contain", "****").and("contain", "injected");
    return this;
  }

  /**
   * The only credential that may go out is the gateway's own. Without a GITHUB_TOKEN on the gateway
   * the request goes out anonymous, so the upstream must refuse it.
   */
  shouldNotForwardTheSandboxCredential() {
    this.forwarded().then(($forwarded) => {
      const sent = $forwarded.find("dt").filter((_, dt) => /^authorization:$/i.test(dt.innerText));
      if (sent.length > 0) this.shouldHaveInjected("Authorization");
      else this.shouldShow(/^4\d\d$/);
    });
    return this;
  }

  private received() {
    return this.column("Sent by the sandbox");
  }

  private forwarded() {
    return this.column("Forwarded by the gateway");
  }

  private column(title: string) {
    return this.root().contains("h3", title).parent();
  }

  private header(column: Cypress.Chainable<JQuery<HTMLElement>>, name: string) {
    return column.contains("dt", new RegExp(`^${name}:$`, "i")).next("dd");
  }
}
