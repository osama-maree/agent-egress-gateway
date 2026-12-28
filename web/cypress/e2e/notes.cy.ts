import { AppPage } from "../pages/AppPage";

describe("notes", () => {
  const app = new AppPage();

  beforeEach(() => {
    app.open();
    app.chat.ask("List my notes");
    app.chat.shouldShow("Ran bash in the sandbox");
  });

  it("asking for the notes → lists them through the gateway, which adds the key", () => {
    app.chat.shouldHaveOutput("Gateway idea", "Rotate the staging API key");

    app.log.shouldHaveOnlySuccessfulRequests();
    app.log
      .latest()
      .shouldShow("credential added")
      .expand()
      .shouldHaveBeenForwardedTo("POST", "http://notes-mcp:8000/mcp")
      .shouldHaveInjected("X-API-Key");
  });
});
