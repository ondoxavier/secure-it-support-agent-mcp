"""Discussion avec l'agent dans le terminal, en affichant chaque étape du graphe.

    python -m src.agent.cli

Tape « quit » pour sortir.
"""

import asyncio
import sys
import uuid

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.checkpoint.memory import InMemorySaver

from src.agent.runtime import open_agent, run_config


def _show(node: str, message) -> None:
    if isinstance(message, AIMessage) and message.tool_calls:
        for call in message.tool_calls:
            print(f"  🔧 [{node}] appel {call['name']}({call['args']})")
    elif isinstance(message, ToolMessage):
        text = str(message.content).replace("\n", " ")
        print(f"  📥 [{node}] résultat {message.name} : {text[:200]}{'…' if len(text) > 200 else ''}")
    elif isinstance(message, AIMessage):
        print(f"\n🤖 {message.text}\n")


async def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    thread_id = uuid.uuid4().hex  # une conversation = un thread (mémoire du checkpointer)
    async with open_agent(checkpointer=InMemorySaver()) as agent:
        print("Agent de support IT prêt. Tape « quit » pour sortir.\n")
        while True:
            question = (await asyncio.to_thread(input, "🧑 ")).strip()
            if question.lower() in {"quit", "exit", "q"}:
                break
            if not question:
                continue
            async for update in agent.astream(
                {"messages": [HumanMessage(question)]}, run_config(thread_id), stream_mode="updates"
            ):
                for node, output in update.items():
                    for message in (output or {}).get("messages", []):
                        _show(node, message)


if __name__ == "__main__":
    asyncio.run(main())
