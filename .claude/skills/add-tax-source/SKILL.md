---
name: add-tax-source
description: >-
  Adds an official Canada Revenue Agency or Government of Ontario page to the Tax
  Learning Centre's RAG corpus: registers the URL, downloads and chunks it, re-checks
  the no-match threshold and retrieval accuracy, and updates the UI's source count.
  Use when asked to "add a tax source", "teach TaxBuddy about <tax topic>", "the Tax
  Centre can't answer X", or when a tax question gets "no official source found" for
  an in-scope topic. Only official government pages qualify.
paths: "data/tax_*/**"
---

# Add a Tax Source

Every tax answer must come from an official page and cite it
([ai/context/conventions/security.md](../../../ai/context/conventions/security.md)).
This skill grows the corpus without breaking the calibrated no-match rule.

## Procedure

1. **Check the source.** Only `canada.ca` (CRA) or `ontario.ca` pages written for
   individuals. A page written for schools or employers (for example the T2202 page,
   which is for institutions) retrieves well but answers the wrong audience: prefer the
   student- or taxpayer-facing page.
2. **Register it** in `data/tax_sources.json`: `id` (kebab-case, publisher prefix
   `cra-`/`on-`), `title`, `publisher` ("Canada Revenue Agency" or "Government of
   Ontario"), `url`.
3. **Download it** (network needed): `PYTHONPATH=backend .venv/bin/python -m app.rag.ingest`.
   It writes `data/tax_docs/<id>.json` (headings and paragraphs). Open the file and
   check the content is the page's body, not navigation.
4. **Re-check retrieval and the threshold.** Add 1 to 2 in-scope questions for the new
   page to `evaluation/retrieval_calibration.json`, then run
   `cd backend && ../.venv/bin/python -m app.evaluation.run_agent_eval --retrieval-only`.
   If the best threshold moved, update `MIN_SCORES` in `backend/app/services.py`
   with the date and result in its comment. Never tune it on `agent_questions.json`.
5. **Update the copy.** The UI says how many pages it searched
   ("Searched 10 official CRA and Ontario pages" in
   `frontend/src/pages/ask/AnswerCard.tsx`). Update that number and the README's Data
   section. Add a topic chip in `frontend/src/pages/tax/TaxCentrePage.tsx` if useful.
6. **Restart the API.** pgvector is re-indexed from `data/tax_docs/` at startup.

## Definition of done

- [ ] `data/tax_docs/<id>.json` exists with the page's real content and URL
- [ ] Retrieval report in `evaluation/results/retrieval_sentence-transformers.md` regenerated. Threshold still separates in-scope from out-of-scope
- [ ] A question about the new topic in the Tax Learning Centre cites the new page
- [ ] `./scripts/test` passes
