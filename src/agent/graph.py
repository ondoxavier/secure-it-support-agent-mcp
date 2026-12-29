"""Le graphe LangGraph de l'agent.

                 ┌──────────── tools ◄────────────┐ search_docs / query_db
                 ▼                                 │ (exécutés via MCP)
    START ──► agent ──(route)──────────────────────┤
                 ▲                                 │ create_ticket
                 └────────── approval ◄────────────┘ (validation humaine)
                 │
                 └──(pas d'appel d'outil)──► END

- agent    : le LLM (Gemini) lit la conversation et décide : répondre ou appeler un outil.
- tools    : exécute search_docs / query_db sur le serveur MCP, renvoie le résultat au LLM.
- approval : intercepte create_ticket. Phase 4 : simple mise en attente.
             Phase 5 : pause du graphe (interrupt) jusqu'à la décision humaine.

Le LLM ne voit PAS le paramètre approval_token de create_ticket : il propose un ticket,
c'est le code (après décision humaine) qui fournira le jeton au serveur MCP.
"""

import copy
import re
from typing import Literal

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, SystemMessage, ToolMessage
from langchain_core.tools import BaseTool, StructuredTool
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode

from src.agent.prompts import SYSTEM_PROMPT

EXECUTABLE_TOOLS = ("search_docs", "query_db")
APPROVAL_TOOL = "create_ticket"
HIDDEN_PARAMETERS = ("approval_token",)
_APPROVAL_SENTENCE = "Le ticket est soumis à un technicien humain qui l'accepte, le modifie ou le refuse."


def ticket_proposal_tool(mcp_create_ticket: BaseTool) -> StructuredTool:
    """Version de create_ticket présentée au LLM : même schéma, sans approval_token.

    Le schéma vient du serveur MCP (source unique de vérité) ; on retire seulement le
    paramètre que le LLM ne doit pas fournir. Cet outil n'est jamais exécuté directement.
    """
    schema = copy.deepcopy(mcp_create_ticket.args_schema)
    for name in HIDDEN_PARAMETERS:
        schema.get("properties", {}).pop(name, None)
        if name in schema.get("required", []):
            schema["required"].remove(name)

    def _not_executable(**_):
        raise RuntimeError("create_ticket passe obligatoirement par le nœud de validation humaine.")

    return StructuredTool.from_function(
        func=_not_executable,
        name=APPROVAL_TOOL,
        # On retire la phrase sur le jeton (sinon le LLM risque de le réclamer à l'utilisateur)
        description=re.sub(r"Sans jeton.*?refusée\.", _APPROVAL_SENTENCE, mcp_create_ticket.description, flags=re.S),
        args_schema=schema,
    )


def build_graph(llm: BaseChatModel, mcp_tools: list[BaseTool], checkpointer=None, interrupt_before=None):
    tools_by_name = {t.name: t for t in mcp_tools}
    missing = {*EXECUTABLE_TOOLS, APPROVAL_TOOL} - tools_by_name.keys()
    if missing:
        raise RuntimeError(f"Outils absents du serveur MCP : {sorted(missing)}")

    executable = [tools_by_name[name] for name in EXECUTABLE_TOOLS]
    model = llm.bind_tools([*executable, ticket_proposal_tool(tools_by_name[APPROVAL_TOOL])])

    async def agent(state: MessagesState):
        response = await model.ainvoke([SystemMessage(SYSTEM_PROMPT), *state["messages"]])
        return {"messages": [response]}

    def route(state: MessagesState) -> Literal["tools", "approval", "__end__"]:
        last = state["messages"][-1]
        calls = last.tool_calls if isinstance(last, AIMessage) else []
        if not calls:
            return END
        if any(call["name"] == APPROVAL_TOOL for call in calls):
            return "approval"
        return "tools"

    async def approval(state: MessagesState):
        """Phase 4 : aucune écriture, le ticket reste « proposé ». Remplacé en phase 5."""
        messages = []
        for call in state["messages"][-1].tool_calls:
            if call["name"] == APPROVAL_TOOL:
                content = ("Ticket proposé et transmis pour validation à un technicien. "
                           "Il n'est PAS encore créé.")
            else:
                content = "Non exécuté : la création de ticket doit être traitée seule."
            messages.append(ToolMessage(content=content, tool_call_id=call["id"], name=call["name"]))
        return {"messages": messages}

    graph = StateGraph(MessagesState)
    graph.add_node("agent", agent)
    # handle_tool_errors : une erreur d'outil (SQL refusé...) revient au LLM, qui peut se corriger
    graph.add_node("tools", ToolNode(executable, handle_tool_errors=True))
    graph.add_node("approval", approval)
    graph.add_edge(START, "agent")
    graph.add_conditional_edges("agent", route)
    graph.add_edge("tools", "agent")
    graph.add_edge("approval", "agent")
    return graph.compile(checkpointer=checkpointer, interrupt_before=interrupt_before)
