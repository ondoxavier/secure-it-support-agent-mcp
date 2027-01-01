"""Discussion avec l'agent dans le terminal, en affichant chaque étape du graphe.

    python -m src.agent.cli

Quand l'agent propose un ticket, le graphe se met en PAUSE et le terminal joue le rôle
du technicien : accepter, modifier ou refuser. Tape « quit » pour sortir.
"""

import asyncio
import sys
import uuid

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command
from pydantic import ValidationError

from src.agent.human_review import ProposalExpired, build_resume, pending_ticket
from src.agent.runtime import open_agent, run_config

EDITABLE_FIELDS = ("title", "description", "priority", "category")


def _show(node: str, message) -> None:
    if isinstance(message, AIMessage) and message.tool_calls:
        for call in message.tool_calls:
            print(f"  🔧 [{node}] appel {call['name']}({call['args']})")
    elif isinstance(message, ToolMessage):
        text = str(message.content).replace("\n", " ")
        print(f"  📥 [{node}] résultat {message.name} : {text[:200]}{'…' if len(text) > 200 else ''}")
    elif isinstance(message, AIMessage):
        print(f"\n🤖 {message.text}\n")


async def _ask(prompt: str) -> str:
    return (await asyncio.to_thread(input, prompt)).strip()


async def _human_decision(pending: dict) -> dict:
    """Le terminal joue le rôle du technicien ; renvoie la valeur de reprise du graphe."""
    print("\n" + "─" * 60)
    print("⏸️  VALIDATION HUMAINE REQUISE : l'agent propose ce ticket")
    for field in EDITABLE_FIELDS:
        print(f"   {field:<12} : {pending['ticket'][field]}")
    print("─" * 60)
    reviewer = await _ask("Votre nom (technicien) : ") or "technicien"
    while True:
        choice = (await _ask("[a]ccepter / [m]odifier / [r]efuser ? ")).lower()
        try:
            if choice.startswith("a"):
                return build_resume(pending, "approve", reviewer)
            if choice.startswith("m"):
                edits = {}
                for field in EDITABLE_FIELDS:
                    value = await _ask(f"   {field} [{pending['ticket'][field]}] : ")
                    if value:
                        edits[field] = value
                return build_resume(pending, "edit", reviewer, edits=edits)
            if choice.startswith("r"):
                return build_resume(pending, "reject", reviewer, reason=await _ask("Motif du refus : "))
        except ValidationError as exc:
            print(f"   ❌ Modification invalide : {exc.errors()[0]['msg']}. Recommencez.")
        except ProposalExpired as exc:
            print(f"   ⌛ {exc}")
            return build_resume(pending, "reject", reviewer, reason="proposition expirée")


async def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    thread_id = uuid.uuid4().hex  # une conversation = un thread (mémoire du checkpointer)
    config = run_config(thread_id)
    async with open_agent(checkpointer=InMemorySaver()) as agent:
        print("Agent de support IT prêt. Tape « quit » pour sortir.\n")
        while True:
            question = await _ask("🧑 ")
            if question.lower() in {"quit", "exit", "q"}:
                break
            if not question:
                continue
            graph_input = {"messages": [HumanMessage(question)]}
            while graph_input is not None:
                async for update in agent.astream(graph_input, config, stream_mode="updates"):
                    for node, output in update.items():
                        if isinstance(output, dict):
                            for message in output.get("messages", []):
                                _show(node, message)
                # Le graphe s'est-il arrêté sur une demande de validation ?
                snapshot = await agent.aget_state(config)
                pending = pending_ticket({"__interrupt__": snapshot.interrupts})
                graph_input = Command(resume=await _human_decision(pending)) if pending else None


if __name__ == "__main__":
    asyncio.run(main())
