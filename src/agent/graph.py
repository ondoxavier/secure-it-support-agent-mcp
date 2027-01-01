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
- approval : intercepte create_ticket et MET LE GRAPHE EN PAUSE (interrupt) jusqu'à la
             décision d'un humain : accepter, modifier ou refuser. L'état est sauvegardé
             par le checkpointer ; la reprise se fait avec Command(resume=décision).

Le LLM ne voit PAS le paramètre approval_token de create_ticket : il propose un ticket,
c'est le code (après décision humaine) qui fournira le jeton au serveur MCP.
"""

import copy
import re
import time
from typing import Literal

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, SystemMessage, ToolMessage
from langchain_core.tools import BaseTool, StructuredTool
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode
from langgraph.types import interrupt
from pydantic import ValidationError

from src.agent.prompts import SYSTEM_PROMPT
from src.mcp_server.models import TicketDraft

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
    mcp_create_ticket = tools_by_name[APPROVAL_TOOL]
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
        """Validation humaine obligatoire avant create_ticket.

        ATTENTION : à la reprise, LangGraph ré-exécute ce nœud depuis le début, et
        interrupt() renvoie alors la décision humaine. Le code AVANT interrupt() doit donc
        être sans effet de bord (ici : seulement de la validation).
        """
        calls = state["messages"][-1].tool_calls
        ticket_call = next(c for c in calls if c["name"] == APPROVAL_TOOL)
        messages = [
            ToolMessage("Non exécuté : un seul ticket à la fois, sans autre outil en parallèle.",
                        tool_call_id=c["id"], name=c["name"])
            for c in calls if c is not ticket_call
        ]

        def reply(content: str) -> dict:
            return {"messages": [*messages, ToolMessage(content, tool_call_id=ticket_call["id"], name=APPROVAL_TOOL)]}

        # 1. Proposition invalide (ou champ en trop, ex. un « approval_token » inventé) :
        #    on la renvoie au LLM pour correction, sans déranger l'humain.
        try:
            proposal = TicketDraft(**ticket_call["args"])
        except ValidationError as exc:
            errors = "; ".join(f"{'.'.join(map(str, e['loc']))} : {e['msg']}" for e in exc.errors())
            return reply(f"Proposition de ticket invalide, corrige-la : {errors}")

        # 2. PAUSE : le graphe s'arrête ici. La valeur passée à interrupt() est ce que
        #    l'interface humaine affiche ; la reprise fournit la décision.
        decision = interrupt({
            "type": "ticket_approval",
            "ticket": proposal.model_dump(),
            "proposed_at": time.time(),
        })

        # 3. Décision humaine. Toute réponse inattendue est traitée comme un refus (échec fermé).
        if not isinstance(decision, dict):
            decision = {"action": "reject", "reason": "décision invalide"}
        action, reviewer = decision.get("action"), decision.get("reviewer", "inconnu")
        well_formed = isinstance(decision.get("ticket"), dict) and isinstance(decision.get("approval_token"), str)
        if action not in ("approve", "edit") or not well_formed:
            reason = decision.get("reason") or ("non précisé" if action == "reject" else "décision mal formée")
            return reply(f"Ticket REFUSÉ par le technicien {reviewer} (motif : {reason}). "
                         "Aucun ticket n'a été créé.")

        # 4. Création via MCP, avec le contenu validé par l'humain et le jeton qu'il a fait émettre.
        #    Le jeton ne passe jamais par les messages : le LLM ne le voit pas.
        result = await mcp_create_ticket.ainvoke({**decision["ticket"], "approval_token": decision["approval_token"]})
        text = " ".join(p.get("text", "") for p in result) if isinstance(result, list) else str(result)
        if text.startswith("Error executing tool"):
            return reply(f"La création a échoué côté serveur : {text}")
        edited = " (après modification par le technicien)" if action == "edit" else ""
        return reply(f"Ticket créé{edited}, validé par {reviewer}. Réponse du serveur : {text}")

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
