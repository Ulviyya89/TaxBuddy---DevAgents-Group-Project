// One transaction: confirm or correct its category, see why the model suggested it, or delete it.

import { Check, Sparkles, Trash2 } from "lucide-react";
import { useEffect, useState } from "react";

import { CategoryIcon } from "./categoryIcons";
import { Sheet } from "../../components/Sheet";
import { Button, InlineError, Meter, Skeleton, cx } from "../../components/ui";
import { api } from "../../lib/api";
import { cad, longDate, percent } from "../../lib/format";
import type { Prediction, Transaction } from "../../lib/types";

export function TransactionSheet({
  transaction,
  categories,
  onClose,
  onSaved,
  onDeleted,
}: {
  transaction: Transaction | null;
  categories: string[];
  onClose: () => void;
  onSaved: (t: Transaction) => void;
  onDeleted: (id: number) => void;
}) {
  const [choice, setChoice] = useState<string | null>(null);
  const [why, setWhy] = useState<Prediction>();
  const [whyFailed, setWhyFailed] = useState(false);
  const [busy, setBusy] = useState<"save" | "delete" | null>(null);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [error, setError] = useState<string>();

  useEffect(() => {
    let cancelled = false;
    setChoice(transaction?.category ?? null);
    setWhy(undefined);
    setWhyFailed(false);
    setBusy(null);
    setConfirmDelete(false);
    setError(undefined);
    if (transaction && transaction.category_source === "model") {
      api
        .predict(transaction.description, transaction.amount)
        .then((pred) => {
          if (!cancelled) setWhy(pred);
        })
        .catch(() => {
          if (!cancelled) setWhyFailed(true);
        });
    }
    return () => {
      cancelled = true;
    };
  }, [transaction]);

  if (!transaction) return <Sheet open={false} onClose={onClose} title="">{null}</Sheet>;
  const t = transaction;

  async function save() {
    if (!choice) return;
    setBusy("save");
    setError(undefined);
    try {
      onSaved(await api.setCategory(t.id, choice));
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(null);
    }
  }

  async function remove() {
    setBusy("delete");
    setError(undefined);
    try {
      await api.deleteTransaction(t.id);
      onDeleted(t.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(null);
    }
  }

  const unchanged = choice === t.category && !t.needs_review;
  return (
    <Sheet
      open
      wide
      onClose={onClose}
      title={t.description}
      subtitle={`${longDate(t.date)} · ${t.account_name}`}
      footer={
        <>
          {confirmDelete ? (
            <div className="mr-auto flex items-center gap-1.5">
              <Button
                variant="danger"
                icon={<Trash2 className="size-4" />}
                loading={busy === "delete"}
                disabled={busy !== null}
                onClick={remove}
              >
                Confirm delete
              </Button>
              <Button variant="plain" size="sm" disabled={busy !== null} onClick={() => setConfirmDelete(false)}>
                Keep
              </Button>
            </div>
          ) : (
            <Button
              variant="danger"
              className="mr-auto"
              icon={<Trash2 className="size-4" />}
              disabled={busy !== null}
              onClick={() => setConfirmDelete(true)}
            >
              Delete
            </Button>
          )}
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button loading={busy === "save"} disabled={busy !== null || !choice || unchanged} onClick={save}>
            {t.needs_review && choice && choice === t.category ? `Yes, it's ${choice}` : "Save category"}
          </Button>
        </>
      }
    >
      <p className={cx("tabular text-[34px] font-semibold tracking-tight", Number(t.amount) > 0 && "text-good-ink")}>
        {cad(t.amount, { signed: true })}
      </p>

      {t.category_source === "model" && (
        <section className="mt-4 rounded-[16px] bg-surface-2 p-4" aria-label="Why this category">
          <p className="flex items-center gap-1.5 text-[13px] font-semibold text-accent-ink">
            <Sparkles className="size-4" aria-hidden /> Buddy's suggestion
          </p>
          {why ? (
            <>
              <p className="mt-2 text-[14px]">
                {why.needs_review ? (
                  <>
                    TaxBuddy guessed <strong>{why.category}</strong>, but it's only {percent(why.confidence)} sure. It only
                    chooses on its own when it's at least {percent(why.threshold)} sure, so it's asking you.
                  </>
                ) : (
                  <>
                    TaxBuddy is {percent(why.confidence)} sure this is <strong>{why.category}</strong>, so it filed it on its own.
                  </>
                )}
              </p>
              <div className="mt-2.5">
                <Meter share={why.confidence} status={why.needs_review ? "warning" : "good"} label={`How sure: ${percent(why.confidence)}`} />
              </div>
              <details className="mt-3 rounded-xl bg-surface p-3">
                <summary className="cursor-pointer text-[13px] font-medium text-accent-ink">Why this category?</summary>
              {why.top_words.length > 0 && (
                <p className="mt-3 text-[13px] text-ink-2">
                  Factors behind this suggestion:{" "}
                  {why.top_words.map((w) => (
                    <span key={w.word} className="mr-1 inline-block rounded-full bg-surface px-2 py-0.5 font-medium text-ink">
                      {w.word}
                    </span>
                  ))}
                </p>
              )}
              {why.alternatives.length > 0 && (
                <p className="mt-2 text-[13px] text-ink-2">
                  Other possible categories: {why.alternatives.map((a) => `${a.category} (${percent(a.confidence)})`).join(", ")}.
                </p>
              )}
              </details>
            </>
          ) : whyFailed ? (
            <p className="mt-2 text-[13px] text-ink-2">Model explanation isn't available right now.</p>
          ) : (
            <Skeleton className="mt-3 h-16" />
          )}
        </section>
      )}

      <fieldset className="mt-5">
        <legend className="mb-2 text-[15px] font-medium">
          {t.needs_review && t.category ? `Is this ${t.category}? If not, choose the right category.` : "Choose a category"}
        </legend>
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
          {categories.map((c) => (
            <button
              key={c}
              type="button"
              aria-pressed={choice === c}
              onClick={() => setChoice(c)}
              className={cx(
                "relative flex min-h-20 flex-col items-center justify-center gap-1.5 rounded-xl border p-2 text-center text-[13px] font-medium transition",
                choice === c ? "border-accent bg-accent-soft text-accent-ink" : "border-hairline bg-surface text-ink hover:bg-surface-2",
              )}
            >
              <CategoryIcon category={c} />
              <span>{c}</span>
              {choice === c && <Check className="absolute top-2 right-2 size-4 text-accent-ink" aria-hidden />}
            </button>
          ))}
        </div>
      </fieldset>
      <p className="mt-3 text-[13px] text-ink-3">
        Choose the category that best describes this transaction. You can change it later.
      </p>
      <div className="mt-3">
        <InlineError message={error} />
      </div>
    </Sheet>
  );
}
