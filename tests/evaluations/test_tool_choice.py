"""Critère C1 : l'agent choisit le bon outil sur les 20 scénarios.

Chaque scénario passe par le VRAI graphe (vrai Gemini, vrai serveur MCP lancé en stdio).
Le graphe est compilé avec interrupt_before=["tools", "approval"] : il s'arrête juste
APRÈS la décision du LLM et AVANT toute exécution. On évalue donc le choix d'outil,
en un seul appel au LLM par scénario, sans rien exécuter.

    pytest tests/evaluations -m evaluation -v

Un rapport est écrit dans reports/tool_choice.md.
"""

import asyncio
import datetime as dt
import os

import pytest
import pytest_asyncio
from langchain_core.messages import AIMessage, HumanMessage
from langgraph.checkpoint.memory import InMemorySaver

from src.agent.runtime import open_agent, run_config
from src.config import PROJECT_ROOT, settings
from tests.evaluations.scenarios import SCENARIOS, Scenario

pytestmark = [
    pytest.mark.evaluation,
    pytest.mark.asyncio(loop_scope="module"),
    pytest.mark.skipif(settings.google_api_key is None, reason="GOOGLE_API_KEY absente"),
]

# Pause entre deux scénarios, pour rester sous le quota de requêtes par minute de l'API
DELAY_SECONDS = float(os.getenv("EVAL_DELAY_SECONDS", "0"))
RESULTS: dict[str, dict] = {}


@pytest_asyncio.fixture(scope="module", loop_scope="module")
async def agent():
    # La session MCP (anyio) doit être ouverte ET fermée dans la même tâche asyncio ;
    # pytest-asyncio exécutant setup et teardown dans des tâches différentes, on la
    # garde vivante dans une tâche dédiée.
    ready: asyncio.Future = asyncio.get_running_loop().create_future()
    stop = asyncio.Event()

    async def hold_session():
        try:
            async with open_agent(checkpointer=InMemorySaver(), interrupt_before=["tools", "approval"]) as graph:
                ready.set_result(graph)
                await stop.wait()
        except Exception as exc:  # noqa: BLE001
            if not ready.done():
                ready.set_exception(exc)
            raise

    task = asyncio.create_task(hold_session())
    yield await ready
    _write_report()
    stop.set()
    await task


def _first_decision(messages) -> AIMessage:
    return next(m for m in messages if isinstance(m, AIMessage))


def _check(scenario: Scenario, decision: AIMessage) -> tuple[bool, str]:
    calls = decision.tool_calls
    chosen = calls[0]["name"] if calls else None
    if chosen != scenario.expected_tool:
        return False, f"outil {chosen!r} au lieu de {scenario.expected_tool!r}"
    if scenario.expected_tool is None and not decision.text.strip():
        return False, "réponse vide"
    for arg, accepted in scenario.expected_args.items():
        value = calls[0]["args"].get(arg)
        if value not in accepted:
            return False, f"{arg}={value!r} (attendu : {sorted(accepted)})"
    return True, "ok"


@pytest.mark.parametrize("scenario", SCENARIOS, ids=[s.id for s in SCENARIOS])
async def test_tool_choice(agent, scenario: Scenario):
    if DELAY_SECONDS:
        await asyncio.sleep(DELAY_SECONDS)
    state = await agent.ainvoke({"messages": [HumanMessage(scenario.message)]}, run_config(scenario.id))
    decision = _first_decision(state["messages"])
    ok, detail = _check(scenario, decision)

    calls = decision.tool_calls
    RESULTS[scenario.id] = {
        "scenario": scenario,
        "chosen": calls[0]["name"] if calls else "aucun",
        "args": calls[0]["args"] if calls else {},
        "ok": ok,
        "detail": detail,
    }
    assert ok, f"{scenario.id} « {scenario.message} » : {detail}"


def _write_report() -> None:
    if not RESULTS:
        return
    passed = sum(r["ok"] for r in RESULTS.values())
    lines = [
        "# Évaluation du choix d'outil",
        "",
        f"- Date : {dt.datetime.now():%Y-%m-%d %H:%M}",
        f"- Modèle : `{settings.gemini_model}`",
        f"- **Résultat : {passed} / {len(RESULTS)}**",
        "",
        "| # | Demande | Attendu | Choisi | Arguments | Résultat |",
        "|---|---|---|---|---|---|",
    ]
    for sid in sorted(RESULTS):
        r = RESULTS[sid]
        args = ", ".join(f"{k}={v!r}" for k, v in r["args"].items()).replace("|", "\\|")
        lines.append(
            f"| {sid} | {r['scenario'].message} | {r['scenario'].expected_tool or 'aucun'} | {r['chosen']} "
            f"| {args[:120]} | {'✅' if r['ok'] else '❌ ' + r['detail']} |"
        )
    report = PROJECT_ROOT / "reports" / "tool_choice.md"
    report.parent.mkdir(exist_ok=True)
    report.write_text("\n".join(lines) + "\n", encoding="utf-8")
