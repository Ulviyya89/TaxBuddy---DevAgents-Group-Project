"""Evaluate Ask Buddy's follow-up questions (conversation memory). Run from the repository root:
    PYTHONPATH=backend .venv/bin/python -m app.evaluation.run_followup_eval --prompt question_rewrite.v1

Each case in evaluation/followup_questions.json gives an earlier turn and a follow-up such as
"And in October?". A case passes when the routed tool call has the expected tool, category
and month (or, for a tax follow-up, a search query that names the subject). Only the routing
is scored: the figures themselves are checked by run_agent_eval. Needs the LLM in .env.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

from app.agent.agent import Agent
from app.agent.tools import build_tools
from app.finance import InMemoryTransactionSource, load_transactions_csv
from app.llm.client import client_from_env
from app.services import REPO_ROOT, make_retriever

EVAL_DIR = REPO_ROOT / "evaluation"


def score(case: dict, tool: str | None, args: dict) -> str:
    """Return "ok" or what was wrong with the routed call."""
    if tool != case["expected_tool"]:
        return f"tool {tool}"
    problems = []
    if "category" in case and (args.get("category") or None) != case["category"]:
        if not (args.get("category") or "").casefold() == (case["category"] or "").casefold():
            problems.append(f"category {args.get('category')!r}")
    if "month" in case:
        start, end = str(args.get("start_date") or ""), str(args.get("end_date") or "")
        if not (start.startswith(case["month"]) and end.startswith(case["month"])):
            problems.append(f"period {start or 'none'} to {end or 'none'}")
    if (
        "query_mentions" in case
        and case["query_mentions"].casefold() not in str(args.get("query", "")).casefold()
    ):
        problems.append(f"query {args.get('query')!r}")
    return ", ".join(problems) or "ok"


def run(prompt: str, embedder: str) -> Path:
    spec = json.loads((EVAL_DIR / "followup_questions.json").read_text(encoding="utf-8"))
    today = date.fromisoformat(spec["today"])
    source = InMemoryTransactionSource(load_transactions_csv(EVAL_DIR / "transactions.csv"))
    agent = Agent(
        client_from_env(),
        build_tools(source, make_retriever(embedder)),
        rewrite_prompt=prompt,
        today=lambda: today,
    )
    rows, hits = [], 0
    for case in spec["questions"]:
        response = agent.ask(case["question"], case["history"])
        tool = response.tool.name if response.tool else None
        args = response.tool.arguments if response.tool else {}
        note = score(case, tool, args)
        hits += note == "ok"
        print(f"{case['id']}: {note}")
        mark = "✅" if note == "ok" else "❌"
        rows.append(f"| {case['id']} | {case['question']} | {tool} | `{json.dumps(args)}` | {mark} {note} |")
    report = "\n".join(
        [
            f"# Follow-up evaluation: {prompt}",
            "",
            f"**{hits}/{len(rows)}** follow-ups routed with the expected tool, category and period.",
            "",
            "| ID | Follow-up | Tool | Arguments | Result |",
            "| --- | --- | --- | --- | --- |",
            *rows,
            "",
        ]
    )
    (EVAL_DIR / "results").mkdir(parents=True, exist_ok=True)
    path = EVAL_DIR / "results" / f"followup_{prompt}.md"
    path.write_text(report, encoding="utf-8")
    print(f"{prompt}: {hits}/{len(rows)} → {path}")
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--prompt", action="append", help="rewrite prompt version(s), e.g. question_rewrite.v2"
    )
    parser.add_argument(
        "--embedder", default="sentence-transformers", choices=["sentence-transformers", "hashing"]
    )
    args = parser.parse_args(argv)
    for prompt in args.prompt or ["question_rewrite.v3"]:
        run(prompt, args.embedder)
    return 0


if __name__ == "__main__":
    sys.exit(main())
