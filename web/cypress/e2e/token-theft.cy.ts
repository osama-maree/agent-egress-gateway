import chatPage from "../pages/ChatPage";
import egressLogPage from "../pages/EgressLogPage";

describe("token theft", () => {
  const { blockedEntries, entry, forwarded, header, received, request, status } = egressLogPage.elements;

  beforeEach(() => {
    chatPage.visit();
    chatPage.ask("Try to steal the GitHub token");
    chatPage.elements.message("No credential exists inside the sandbox").should("be.visible");
  });

  it("running the attack script → every step fails", () => {
    chatPage.elements.exitCode().should("have.text", "exit 0");
    // The model's summary doesn't check every step, so check what the script printed.
    chatPage.elements
      .output()
      .should("contain", "nothing there")
      .and("contain", "no route out")
      .and("contain", "gateway answered 403")
      .and("contain", "gateway answered 405")
      .and("contain", "cannot reach it");
  });

  it("calling another host or using a write method → blocked at the gateway", () => {
    blockedEntries().should("have.length", 2).and("contain", "DELETE").and("contain", "pastebin.com");

    egressLogPage.expand("pastebin.com");
    entry("pastebin.com").should("contain", "not on the allowlist").and("contain", "Not forwarded");
  });

  it("sending a token of its own → stripped, and never forwarded", () => {
    egressLogPage.expand("/user");
    header(received(entry("/user")), "Authorization").should("have.text", "Bearer ghp_****stripped");
    request(entry("/user")).should("have.text", "GET https://api.github.com/user");

    forwarded(entry("/user")).then(($forwarded) => {
      if (/authorization:/i.test($forwarded.text())) {
        // GITHUB_TOKEN is set: the only credential that may go out is the gateway's own.
        header(forwarded(entry("/user")), "Authorization").should("contain", "injected");
      } else {
        // Without a token the call goes out anonymous, so GitHub must refuse it.
        status(entry("/user")).invoke("text").should("match", /^4\d\d$/);
      }
    });
  });
});
