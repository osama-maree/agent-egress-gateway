"""The same agent, built as a LangGraph graph.

Selected with AGENT_RUNTIME=langgraph. It uses the same model layer, the same
run_in_sandbox tool and the same system prompt as the built-in loop in
agent.py, and yields the same events, so the api and the UI don't care which
one runs. The sandbox and the gateway don't either: the isolation does not
depend on how the agent is written.

    START -> model -> (tool calls?) -> tools -> model -> ... -> END
"""

from __future__ import annotations

import json
from typing import Any, AsyncIterator, Literal

from langchain_core.callbacks import AsyncCallbackManagerForLLMRun
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import (
    AIMessage,
    BaseMessage,
    SystemMessage,
    ToolMessage,
    convert_to_messages,
    convert_to_openai_messages,
)
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.tools import BaseTool, tool
from langchain_core.utils.function_calling import convert_to_openai_tool
from langgraph.errors import GraphRecursionError
from langgraph.graph import START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition

from .agent import AgentEvent, result_event, system_prompt
from .models import ChatModel, Message, ModelError
from .sandbox import RunResult, Sandbox


class ChatModelAdapter(BaseChatModel):
    """Exposes one of our ChatModels (OpenAI-compatible or scripted) as a LangChain chat model."""

    model: Any  # a ChatModel; typed loosely because pydantic can't validate a Protocol

    @property
    def _llm_type(self) -> str:
        return "egress-gateway-adapter"

    def bind_tools(self, tools, **kwargs):
        return self.bind(tools=[convert_to_openai_tool(t) for t in tools], **kwargs)

    def _generate(self, messages, stop=None, run_manager=None, **kwargs) -> ChatResult:
        raise NotImplementedError("this adapter is async only; use ainvoke")

    async def _agenerate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: AsyncCallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> ChatResult:
        turn = await self.model.complete(convert_to_openai_messages(messages), kwargs.get("tools", []))
        calls = [{"id": c.id, "name": c.name, "args": _json_object(c.arguments)} for c in turn.tool_calls]
        message = AIMessage(content=turn.content or "", tool_calls=calls)
        return ChatResult(generations=[ChatGeneration(message=message)])


def sandbox_tool(sandbox: Sandbox) -> BaseTool:
    @tool("run_in_sandbox", response_format="content_and_artifact", parse_docstring=True)
    async def run_in_sandbox(language: Literal["bash", "python"], code: str) -> tuple[str, RunResult]:
        """Run a bash or python script in the sandbox. Returns exit code, stdout and stderr.

        Args:
            language: The interpreter to use.
            code: The script to run.
        """
        result = await sandbox.run(language, code)
        return result.for_model(), result

    return run_in_sandbox


def build_graph(model: ChatModel, sandbox: Sandbox):
    tools = [sandbox_tool(sandbox)]
    llm = ChatModelAdapter(model=model).bind_tools(tools)

    async def call_model(state: MessagesState) -> dict:
        return {"messages": [await llm.ainvoke(state["messages"])]}

    graph = StateGraph(MessagesState)
    graph.add_node("model", call_model)
    graph.add_node("tools", ToolNode(tools))
    graph.add_edge(START, "model")
    graph.add_conditional_edges("model", tools_condition)
    graph.add_edge("tools", "model")
    return graph.compile()


async def run_langgraph_agent(
    history: list[Message],
    model: ChatModel,
    sandbox: Sandbox,
    max_steps: int = 6,
) -> AsyncIterator[AgentEvent]:
    graph = build_graph(model, sandbox)
    messages = [SystemMessage(system_prompt()), *convert_to_messages(history)]
    # One step is a model call plus the tool calls it asks for: two graph supersteps.
    config = {"recursion_limit": 2 * max_steps}

    try:
        async for update in graph.astream({"messages": messages}, config, stream_mode="updates"):
            for node_output in update.values():
                for message in node_output["messages"]:
                    for event in _events_for(message):
                        yield event
    except ModelError as exc:
        yield {"type": "error", "message": str(exc)}
    except GraphRecursionError:
        yield {
            "type": "assistant",
            "text": f"I stopped after {max_steps} steps without reaching an answer.",
            "final": True,
        }


def _events_for(message: BaseMessage) -> list[AgentEvent]:
    if isinstance(message, AIMessage):
        text = message.text
        if not message.tool_calls:
            return [{"type": "assistant", "text": text, "final": True}]
        events: list[AgentEvent] = [{"type": "assistant", "text": text, "final": False}] if text else []
        for call in message.tool_calls:
            args = call["args"]
            if call["name"] == "run_in_sandbox" and {"language", "code"} <= args.keys():
                events.append(
                    {"type": "tool_call", "id": call["id"], "language": args["language"], "code": args["code"]}
                )
        return events

    if isinstance(message, ToolMessage):
        result = message.artifact
        if not isinstance(result, RunResult):  # the tool never ran: unknown tool or bad arguments
            result = RunResult(2, "", message.text, 0)
        return [result_event(message.tool_call_id, result)]

    return []


def _json_object(raw: str) -> dict:
    """Tool arguments as a dict. Anything else becomes {} and fails validation in the tool node,
    which sends the error back to the model, as the built-in loop does."""
    try:
        value = json.loads(raw)
    except ValueError:
        return {}
    return value if isinstance(value, dict) else {}
