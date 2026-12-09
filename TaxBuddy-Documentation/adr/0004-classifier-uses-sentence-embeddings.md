# ADR-0004: The category classifier adds sentence embeddings of the merchant name

**Status:** proposed (needs team agreement)
**Date:** 2026-12-07

## Context

The classifier learned merchant names, not what they sell. On stores it had never
seen, it was no better than the keyword rules. After the synthetic data was widened to
16 to 36 merchants per category (6,000 rows), many names carry no clue a word list could
catch ("NINTENDO ONLINE", "DISTRIBUTEL", "WES CANADA"). The Tax Learning Centre already
loads Sentence Transformers `all-MiniLM-L6-v2`, which knows roughly what such names are.

Measured on development data only (5 folds over train + validation, holding out whole
merchants, the test split not used), macro F1 on unseen merchants was 0.667 with
TF-IDF + keyword hints, 0.728 with an amount-size token added, and 0.811 with the
name's embedding added as well.

## Decision

The classifier's features are word and character TF-IDF, keyword hints, a money-in/out
and amount-size token, and the 384-dimension embedding of the cleaned merchant words
(`NameMeaning` in `backend/app/ml/features.py`). The embedding model is shared with the
retriever (`load_sentence_model`), loaded when the classifier loads, and never pickled
into `ml/artifacts/`. Naive Bayes, which can't take negative values, is still compared,
on the text features only.

## Consequences

**Easier:**

- New stores are categorized better, and more of them are filed without a review.
- Explanations stay readable: the embedding's share is shown as one entry, "meaning of
  the name", next to the words.

**Harder / we accept:**

- Categorizing needs the embedding model: about 90 MB on disk (already needed for the Tax
  Learning Centre) and a one-time download. If it can't load, imports still work and every
  row goes to review (`services.get_classifier` returns `None`).
- pytest loads the real model, an exception to the "no model in unit tests" rule. CI
  caches it (`~/.cache/huggingface`). The first test run on a fresh machine downloads it.
- "Meaning of the name" is not broken down into words, so that part of an explanation
  can't be checked word by word.

## Alternatives considered

- **Amount token only**: kept no new dependency, but unseen-merchant F1 0.728 vs 0.811.
- **A larger embedding model or fine-tuning**: slower and heavier for a laptop demo.
- **Asking the LLM to categorize**: slow per row, and categories would come from the LLM
  rather than an evaluated model with a threshold.
