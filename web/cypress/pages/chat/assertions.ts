import { byTestId } from "../../support/selectors";
import { testIds } from "./testIds";

// The agent runs real code, so an answer can take a while.
const ANSWER_TIMEOUT = 60000;

export const assertions = {
  scriptRan: (language: string) =>
    cy.get(byTestId(testIds.toolRun), { timeout: ANSWER_TIMEOUT }).should("contain", `Ran ${language} in the sandbox`),

  exitCodeIs: (code: number) => cy.get(byTestId(testIds.exitCode)).should("have.text", `exit ${code}`),

  outputContains: (...lines: string[]) =>
    lines.forEach((line) => cy.get(byTestId(testIds.output)).should("contain", line)),

  agentSays: (text: string) => cy.contains(byTestId(testIds.message), text, { timeout: ANSWER_TIMEOUT }).should("exist"),
};
