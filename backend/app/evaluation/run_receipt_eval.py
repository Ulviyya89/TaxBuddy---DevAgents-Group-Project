"""Evaluate receipt reading on the synthetic photos in ``evaluation/receipts/``.

    cd backend && ../.venv/bin/python -m app.evaluation.run_receipt_eval
    cd backend && ../.venv/bin/python -m app.evaluation.run_receipt_eval --max-cost 0.50

Uses the vision model from ``VISION_MODEL`` (+ ``VISION_*``/``LLM_*``). Each receipt is
scored field by field (readable, date, merchant, total) against ``expected.json``; a
receipt is correct only when every field matches. The run stops if its estimated cost
passes ``--max-cost`` (USD, default 2.00). Report: ``evaluation/results/receipts_<model>.md``.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import date
from decimal import Decimal

from app.evaluation.cost import DEFAULT_MAX_COST, BudgetExceeded, check_budget
from app.imports.receipt import ReceiptError, ReceiptUnavailable, read_receipt
from app.llm.client import vision_client_from_env
from app.services import REPO_ROOT

RECEIPTS_DIR = REPO_ROOT / "evaluation" / "receipts"
RESULTS_DIR = REPO_ROOT / "evaluation" / "results"
TODAY = date(2026, 12, 7)  # fixed, so "a date in the future" means the same on every run
FIELDS = ("readable", "date", "merchant", "total")


def _norm(field: str, value: object) -> object:
    if value is None:
        return None
    if field == "merchant":
        return " ".join(str(value).casefold().split())
    if field == "total":
        return Decimal(str(value)).quantize(Decimal("0.01"))
    return str(value) if field == "date" else value


def read(client, image: bytes) -> tuple[dict, str]:
    """What the app would show for one photo, as the four fields, plus a note."""
    try:
        draft = read_receipt(client, image, today=TODAY)
    except ReceiptUnavailable:
        raise
    except ReceiptError as exc:
        return {"readable": False, "date": None, "merchant": None, "total": None}, str(exc)
    got = {"readable": True, "date": draft.date, "merchant": draft.merchant, "total": draft.total}
    return got, "ok"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Evaluate receipt reading on synthetic photos.")
    parser.add_argument("--max-cost", type=Decimal, default=DEFAULT_MAX_COST, help="USD limit for the run")
    args = parser.parse_args(argv)
    client = vision_client_from_env()
    if client is None:
        print("Set VISION_MODEL (for example muse-ember-1.0) to evaluate receipt reading.")
        return 2

    expected = json.loads((RECEIPTS_DIR / "expected.json").read_text(encoding="utf-8"))
    rows, correct, field_hits = [], 0, dict.fromkeys(FIELDS, 0)
    cost = Decimal("0")
    try:
        for case in expected:
            started = time.perf_counter()
            got, note = read(client, (RECEIPTS_DIR / case["file"]).read_bytes())
            seconds = time.perf_counter() - started
            wrong = [f for f in FIELDS if _norm(f, got[f]) != _norm(f, case[f])]
            for f in FIELDS:
                field_hits[f] += f not in wrong
            correct += not wrong
            cost = check_budget([client], args.max_cost)
            shown = ", ".join(f"{f}={got[f]}" for f in FIELDS[1:]) if got["readable"] else note
            rows.append(
                f"| {case['id']} | {case['note']} | {'✅' if not wrong else '❌ ' + ', '.join(wrong)} "
                f"| {shown.replace('|', '/')} | {seconds:.1f}s |"
            )
            print(f"{case['id']}: {'ok' if not wrong else 'WRONG ' + ', '.join(wrong)} ({shown})")
    except (BudgetExceeded, ReceiptUnavailable) as exc:
        print(f"stopped: {exc}")
        return 1

    total = len(expected)
    effort = client.reasoning_effort or "model default"
    report = "\n".join(
        [
            f"# Receipt reading evaluation: {client.model}",
            "",
            f"Prompt: `receipt_extract.v1` · reasoning effort: `{effort}` · "
            f"receipts: {total} (synthetic, `evaluation/receipts/`) · as of {TODAY}",
            "",
            f"**All fields right: {correct}/{total}** · "
            + " · ".join(f"{f}: {field_hits[f]}/{total}" for f in FIELDS),
            "",
            f"Tokens: {client.prompt_tokens:,} in, {client.completion_tokens:,} out · "
            f"estimated cost: USD {cost:.4f}",
            "",
            "| ID | Case | Result | Read | Time |",
            "| --- | --- | --- | --- | --- |",
            *rows,
            "",
        ]
    )
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    path = RESULTS_DIR / f"receipts_{client.model.replace(':', '-')}.md"
    path.write_text(report, encoding="utf-8")
    print(f"\n{correct}/{total} receipts fully right, USD {cost:.4f} → {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
