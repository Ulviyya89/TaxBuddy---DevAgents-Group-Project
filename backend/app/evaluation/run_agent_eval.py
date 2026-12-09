"""Evaluate the agent and the retriever. Run from the repository root:

    PYTHONPATH=backend .venv/bin/python -m app.evaluation.run_agent_eval --retrieval-only
    PYTHONPATH=backend .venv/bin/python -m app.evaluation.run_agent_eval --prompt router.v1 --prompt router.v3

``--retrieval-only`` needs no LLM: it measures whether the right official page ranks in
the top 3, and picks the no-match threshold on evaluation/retrieval_calibration.json.
The agent run needs the LLM configured in .env (default: local Ollama) and reports
correct answers, correct tool choice and every failure. Reports go to evaluation/results/.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import date
from decimal import Decimal
from itertools import pairwise
from pathlib import Path

from app.agent.agent import Agent
from app.agent.schemas import AgentResponse
from app.agent.tools import build_tools
from app.evaluation.cost import DEFAULT_MAX_COST, BudgetExceeded, check_budget
from app.finance import InMemoryTransactionSource, load_transactions_csv
from app.llm.client import DEFAULT_MODEL, client_from_env
from app.services import REPO_ROOT, make_retriever

EVAL_DIR = REPO_ROOT / "evaluation"
RESULTS_DIR = EVAL_DIR / "results"


def _doc_ids_by_url() -> dict[str, str]:
    sources = json.loads((REPO_ROOT / "data" / "tax_sources.json").read_text(encoding="utf-8"))
    return {s["url"]: s["id"] for s in sources}


def score(question: dict, response: AgentResponse, doc_ids: dict[str, str]) -> tuple[bool, bool, str]:
    """Return (tool correct, answer correct, note) for one question."""
    tool = response.tool.name if response.tool else None
    tool_ok = tool in question["expected_tools"]
    if question["type"] == "no_match":
        return tool_ok, response.status == "no_match", f"status={response.status}"
    if response.status != "answered":
        return tool_ok, False, f"status={response.status}"
    text = response.answer.casefold().replace(",", "")
    notes = []
    missing = [e for e in question.get("expect_all", []) if e.casefold() not in text]
    if missing:
        notes.append(f"missing {missing}")
    if question.get("expect_any") and not any(e.casefold() in text for e in question["expect_any"]):
        notes.append(f"none of {question['expect_any']}")
    if question["type"] == "tax":
        cited = {doc_ids.get(s.url, s.url) for s in response.sources}
        if not cited & set(question["expected_docs"]):
            notes.append(f"cited {sorted(cited)}")
    return tool_ok, not notes, ", ".join(notes) or "ok"


def run_agent(prompt: str, embedder: str, max_cost: Decimal = DEFAULT_MAX_COST) -> Path:
    spec = json.loads((EVAL_DIR / "agent_questions.json").read_text(encoding="utf-8"))
    today = date.fromisoformat(spec["today"])
    source = InMemoryTransactionSource(load_transactions_csv(EVAL_DIR / "transactions.csv"))
    llm = client_from_env()
    agent = Agent(
        llm, build_tools(source, make_retriever(embedder)), router_prompt=prompt, today=lambda: today
    )
    doc_ids = _doc_ids_by_url()

    rows, tool_hits, answer_hits = [], 0, 0
    cost = Decimal("0")
    for q in spec["questions"]:
        started = time.perf_counter()
        response = agent.ask(q["question"])
        seconds = time.perf_counter() - started
        tool_ok, answer_ok, note = score(q, response, doc_ids)
        tool_hits += tool_ok
        answer_hits += answer_ok
        preview = " ".join(response.answer.split())[:160].replace("|", "/")
        rows.append(
            f"| {q['id']} | {q['question']} | {response.tool.name if response.tool else 'none'} "
            f"| {response.explanation_source} "
            f"| {'✅' if tool_ok else '❌'} | {'✅' if answer_ok else '❌'} | {note} "
            f"| {preview} | {seconds:.1f}s |"
        )
        cost = check_budget([llm], max_cost)
        verdicts = f"tool {'ok' if tool_ok else 'WRONG'}, answer {'ok' if answer_ok else 'WRONG'}"
        print(f"{q['id']}: {verdicts} ({note})")

    total = len(spec["questions"])
    report = "\n".join(
        [
            f"# Agent evaluation: {prompt}",
            "",
            f"Model: `{llm.model}` · embedder: `{embedder}` · questions: {total} · as of {today}",
            "",
            f"**Correct answers: {answer_hits}/{total}** · **Correct tool: {tool_hits}/{total}**",
            "",
            f"Tokens: {llm.prompt_tokens:,} in, {llm.completion_tokens:,} out · "
            f"estimated cost: USD {cost:.4f} · reasoning effort: `{llm.reasoning_effort or 'model default'}`",
            "",
            "| ID | Question | Tool chosen | Source | Tool | Answer | Note | Answer given | Time |",
            "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
            *rows,
            "",
        ]
    )
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    # The default local model keeps the original file names; other models get their own.
    suffix = "" if llm.model == DEFAULT_MODEL else "." + llm.model.replace(":", "-")
    path = RESULTS_DIR / f"agent_{prompt}{suffix}.md"
    path.write_text(report, encoding="utf-8")
    print(f"\n{prompt}: answers {answer_hits}/{total}, tools {tool_hits}/{total} → {path}")
    return path


def choose_threshold(in_scope: list[float], out_of_scope: list[float]) -> tuple[float, int]:
    """The cut that classifies the most calibration queries correctly (ties: lowest cut),
    placed midway between neighbouring scores. Returns (threshold, correct count)."""
    candidates = sorted(set(in_scope + out_of_scope))
    cuts = [(a + b) / 2 for a, b in pairwise(candidates)] or candidates
    best = max(
        cuts,
        key=lambda t: (sum(s >= t for s in in_scope) + sum(s < t for s in out_of_scope), -t),
    )
    correct = sum(s >= best for s in in_scope) + sum(s < best for s in out_of_scope)
    return round(best, 3), correct


def run_retrieval(embedder: str) -> Path:
    retriever = make_retriever(embedder)
    doc_ids = _doc_ids_by_url()
    calibration = json.loads((EVAL_DIR / "retrieval_calibration.json").read_text(encoding="utf-8"))
    spec = json.loads((EVAL_DIR / "agent_questions.json").read_text(encoding="utf-8"))

    def best(query: str, expected_docs: list[str] | None = None) -> tuple[float, list[str]]:
        ranked = retriever.search(query, k=3)
        docs = [doc_ids.get(m.chunk.url, m.chunk.url) for m in ranked]
        if expected_docs is not None:
            expected = set(expected_docs)
            relevant = [m.score for m, d in zip(ranked, docs, strict=True) if d in expected]
            return max(relevant, default=0.0), docs
        return max((m.score for m in ranked), default=0.0), docs

    in_scores = [best(c["query"], c.get("expected_docs"))[0] for c in calibration["in_scope"]]
    out_scores = [best(q)[0] for q in calibration["out_of_scope"]]
    threshold, correct = choose_threshold(in_scores, out_scores)
    n_cal = len(in_scores) + len(out_scores)

    rows, hit1, hit3, tax_total, nm_ok, nm_total = [], 0, 0, 0, 0, 0
    for q in spec["questions"]:
        if q["type"] == "finance":
            continue
        score_, top = best(q["question"])
        if q["type"] == "tax":
            tax_total += 1
            h1 = bool(top) and top[0] in q["expected_docs"]
            h3 = bool(set(top) & set(q["expected_docs"]))
            hit1 += h1
            hit3 += h3
            verdict = f"hit@1 {'✅' if h1 else '❌'} hit@3 {'✅' if h3 else '❌'}"
            verdict += "" if score_ >= threshold else " (below threshold: would be no-match)"
        else:
            nm_total += 1
            ok = score_ < threshold
            nm_ok += ok
            verdict = f"no-match by threshold {'✅' if ok else '❌ (left to the LLM)'}"
        rows.append(f"| {q['id']} | {q['question']} | {score_:.3f} | {', '.join(top)} | {verdict} |")

    report = "\n".join(
        [
            f"# Retrieval evaluation: {embedder}",
            "",
            "## Threshold calibration (evaluation/retrieval_calibration.json)",
            "",
            f"In-scope best scores: {', '.join(f'{s:.3f}' for s in sorted(in_scores))}",
            "",
            f"Out-of-scope best scores: {', '.join(f'{s:.3f}' for s in sorted(out_scores))}",
            "",
            f"**Chosen threshold: {threshold}**, which classifies {correct}/{n_cal} calibration "
            "queries correctly.",
            "",
            "## Test questions (agent test set, tax and no-match only)",
            "",
            f"**hit@1: {hit1}/{tax_total} · hit@3: {hit3}/{tax_total} · "
            f"no-match caught by threshold alone: {nm_ok}/{nm_total}**",
            "",
            "| ID | Question | Best score | Top 3 documents | Result |",
            "| --- | --- | --- | --- | --- |",
            *rows,
            "",
        ]
    )
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    path = RESULTS_DIR / f"retrieval_{embedder}.md"
    path.write_text(report, encoding="utf-8")
    print(report)
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Evaluate the TaxBuddy agent and retriever.")
    parser.add_argument("--prompt", action="append", help="router prompt version(s), e.g. router.v3")
    parser.add_argument(
        "--embedder", default="sentence-transformers", choices=["sentence-transformers", "hashing"]
    )
    parser.add_argument("--retrieval-only", action="store_true", help="evaluate retrieval; no LLM needed")
    parser.add_argument(
        "--max-cost", type=Decimal, default=DEFAULT_MAX_COST, help="stop a paid run past this many USD"
    )
    args = parser.parse_args(argv)
    if args.retrieval_only:
        run_retrieval(args.embedder)
        return 0
    for prompt in args.prompt or ["router.v3"]:
        try:
            run_agent(prompt, args.embedder, args.max_cost)
        except BudgetExceeded as exc:
            print(f"stopped: {exc}")
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
