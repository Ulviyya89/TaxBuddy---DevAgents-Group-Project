// Account and profile, appearance, how the AI works (model card, live status) and data reset.

import { Cpu, Database, LogOut, RotateCcw, Sparkles } from "lucide-react";
import type { ReactNode } from "react";
import { useState } from "react";
import { useNavigate } from "react-router";

import { Sheet } from "../components/Sheet";
import { useToast } from "../components/Toast";
import { Button, Card, ErrorState, Field, InlineError, PageHeader, SegmentedControl, Skeleton, StatusPill, TextInput } from "../components/ui";
import { api } from "../lib/api";
import { percent } from "../lib/format";
import { clearStoredConversations, useShell } from "../lib/shell";
import type { ThemeChoice } from "../lib/theme";
import { setTheme, storedTheme } from "../lib/theme";
import { useApi } from "../lib/useApi";

function Row({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex items-center justify-between gap-4 border-t border-hairline py-3 first:border-t-0 first:pt-0">
      <span className="text-[14px] text-ink-2">{label}</span>
      <span className="min-w-0 break-words text-right text-[14px] font-medium">{children}</span>
    </div>
  );
}

const MODEL_LABELS: Record<string, string> = {
  logistic_regression: "logistic regression",
  linear_svm: "linear SVM",
  naive_bayes: "Naive Bayes",
};

function ModelCardSection() {
  const { data: card, error, reload } = useApi(api.modelCard);
  if (error) return <ErrorState message={error} onRetry={reload} />;
  if (!card) return <Skeleton className="h-64" />;
  const modelLabel = MODEL_LABELS[card.model] ?? card.model.replaceAll("_", " ");
  const competingModels = Object.entries(MODEL_LABELS)
    .filter(([key]) => key !== card.model)
    .map(([, label]) => label)
    .join(" and ");
  const rows: [string, number, number, number][] = [
    ["Macro F1", card.train_fit.macro_f1, card.test.macro_f1, card.baseline_test.macro_f1],
    ["Accuracy", card.train_fit.accuracy, card.test.accuracy, card.baseline_test.accuracy],
    ["Macro precision", card.train_fit.macro_precision, card.test.macro_precision, card.baseline_test.macro_precision],
    ["Macro recall", card.train_fit.macro_recall, card.test.macro_recall, card.baseline_test.macro_recall],
  ];
  return (
    <div className="flex min-w-0 flex-col gap-6">
      <p className="text-[14px] text-ink-2">
        A <strong className="text-ink">{modelLabel}</strong> model on TF-IDF word, character and semantic features
        picks each imported transaction's category. It was chosen over {competingModels} on validation macro F1, then
        scored once on a held-out test set. Below <strong className="text-ink">{percent(card.threshold)}</strong>{" "}
        confidence the category is only a suggestion and the transaction goes to your review queue: on validation that
        kept auto-filed categories at least {percent(card.target_precision)} right.
      </p>
      <div className="overflow-x-auto">
        <table className="tabular w-full text-[13px] sm:text-[14px]">
          <thead className="text-left text-[12px] text-ink-3">
            <tr>
              <th className="py-1.5 pr-2 font-medium">Metric</th>
              <th className="py-1.5 px-2 text-right font-medium">Train</th>
              <th className="py-1.5 px-2 text-right font-medium">Test</th>
              <th className="py-1.5 pl-2 text-right font-medium">Baseline (test)</th>
            </tr>
          </thead>
          <tbody>
            {rows.map(([name, fit, test, base]) => (
              <tr key={name} className="border-t border-hairline">
                <td className="py-2 pr-2">{name}</td>
                <td className="py-2 px-2 text-right text-ink-2">{fit.toFixed(3)}</td>
                <td className="py-2 px-2 text-right font-semibold">{test.toFixed(3)}</td>
                <td className="py-2 pl-2 text-right text-ink-2">{base.toFixed(3)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="rounded-[14px] bg-warning-soft p-4 text-[14px]">
        <StatusPill status="warning">Where it can mislead</StatusPill>
        <p className="mt-2 text-ink">
          On merchants it has never seen, macro F1 drops to {card.unseen_merchants.model.macro_f1.toFixed(2)} (the
          keyword rules get {card.unseen_merchants.baseline.macro_f1.toFixed(2)}). For a new store it leans on words like
          "rent" or "barber", and can be confidently wrong when a name shares words with another category. Most
          confused:{" "}
          {card.top_confusions
            .slice(0, 3)
            .map((c) => `${c.true} read as ${c.predicted} (${c.count})`)
            .join("; ")}
          .
        </p>
      </div>
      <div>
        <h3 className="mb-3 text-[15px] font-semibold">Example predictions, explained</h3>
        <ul className="grid gap-3 md:grid-cols-3">
          {card.examples.map((ex) => (
            <li key={ex.case} className="rounded-[14px] bg-surface-2 p-4">
              <p className="eyebrow">{ex.case}</p>
              <p className="mt-1.5 truncate font-mono text-[13px]" title={ex.description}>
                {ex.description}
              </p>
              <p className="mt-1 text-[13px] text-ink-2">
                → <strong className="text-ink">{ex.predicted}</strong> at {percent(ex.confidence)}
                {ex.predicted !== ex.true && <> (actually {ex.true})</>}
              </p>
              <div className="mt-2 flex flex-wrap gap-1">
                {ex.top_words.map((w) => (
                  <span key={w.word} className="rounded-full bg-surface px-2 py-0.5 text-[12px] text-ink-2">
                    {w.word.replace(/^money(in|out)$/, "money $1")} <span className="tabular text-ink-3">+{w.weight.toFixed(2)}</span>
                  </span>
                ))}
              </div>
            </li>
          ))}
        </ul>
      </div>
      <details className="rounded-[14px] bg-surface-2 p-4">
        <summary className="cursor-pointer text-[14px] font-medium">Confusion matrix (test set)</summary>
        <img
          src={api.confusionMatrixUrl}
          alt="Confusion matrix of true versus predicted categories on the test set"
          className="mt-3 w-full max-w-2xl rounded-[10px] bg-white"
        />
      </details>
    </div>
  );
}

export default function Settings() {
  const { email, profile, setProfile, refreshBadges } = useShell();
  const toast = useToast();
  const navigate = useNavigate();
  const [name, setName] = useState(profile.display_name);
  const [theme, setThemeChoice] = useState<ThemeChoice>(storedTheme());
  const [confirmReset, setConfirmReset] = useState(false);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string>();
  const status = useApi(api.status);

  async function saveName() {
    setBusy("name");
    try {
      setProfile(await api.updateProfile({ display_name: name.trim() }));
      toast("Name saved");
    } catch (err) {
      toast(err instanceof Error ? err.message : String(err), "error");
    } finally {
      setBusy(null);
    }
  }

  async function signOut() {
    setBusy("signout");
    try {
      await api.signOut();
      clearStoredConversations();
      navigate("/login", { replace: true });
    } catch (err) {
      toast(err instanceof Error ? err.message : String(err), "error");
      setBusy(null);
    }
  }

  async function reset(loadDemo: boolean) {
    setBusy(loadDemo ? "demo" : "reset");
    setError(undefined);
    try {
      if (loadDemo) await api.seedDemo();
      else await api.resetDemo();
      clearStoredConversations();
      setProfile(await api.profile());
      refreshBadges();
      setConfirmReset(false);
      toast(loadDemo ? "Demo profile loaded" : "All data deleted");
      navigate(loadDemo ? "/" : "/welcome");
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(null);
    }
  }

  const s = status.data;
  return (
    <>
      <PageHeader title="Settings" />
      <div className="grid gap-5 lg:grid-cols-2">
        <Card title="Profile">
          <div className="flex items-end gap-2">
            <div className="flex-1">
              <Field label="Name">
                {(id) => <TextInput id={id} value={name} maxLength={80} onChange={(e) => setName(e.target.value)} />}
              </Field>
            </div>
            <Button variant="secondary" loading={busy === "name"} disabled={name.trim() === profile.display_name} onClick={saveName}>
              Save
            </Button>
          </div>
          <p className="mt-3 text-[13px] text-ink-3">Province: Ontario. Federal and Ontario tax guidance only.</p>
          <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-hairline pt-4">
            <p className="min-w-0 flex-1 truncate text-[14px] text-ink-2" title={email}>
              Signed in as <span className="font-medium text-ink">{email}</span>
            </p>
            <Button
              variant="secondary"
              className="shrink-0 whitespace-nowrap"
              icon={<LogOut className="size-4" />}
              loading={busy === "signout"}
              onClick={signOut}
            >
              Sign out
            </Button>
          </div>
        </Card>

        <Card title="Appearance">
          <SegmentedControl
            label="Theme"
            value={theme}
            onChange={(value) => {
              setThemeChoice(value);
              setTheme(value);
            }}
            options={[
              { value: "system", label: "Automatic" },
              { value: "light", label: "Light" },
              { value: "dark", label: "Dark" },
            ]}
          />
        </Card>

        <Card title={<span className="flex items-center gap-2"><Cpu className="size-4 text-accent-ink" />AI and service status</span>} subtitle="Manage your connected AI features">
          {status.error ? (
            <ErrorState message={status.error} onRetry={status.reload} />
          ) : !s ? (
            <Skeleton className="h-40" />
          ) : (
            <div>
              <Row label="Language model">
                {s.llm.model}{" "}
                <StatusPill status={s.llm.reachable ? "good" : "critical"}>{s.llm.reachable ? "Running" : "Not reachable"}</StatusPill>
              </Row>
              <details className="my-3 rounded-xl bg-surface-2 p-3">
                <summary className="cursor-pointer text-[14px] font-medium">Advanced AI configuration</summary>
                <div className="mt-3">
                  <Row label="Tool-choice prompt">{s.router_prompt}</Row>
                  <Row label="Tax search">
                    {s.retrieval.embedder} · {s.retrieval.vector_store}
                  </Row>
                  <Row label="“No match” below">similarity {s.retrieval.min_score.toFixed(3)}</Row>
                </div>
              </details>
              <Row label="Category model">{s.classifier ? `${s.classifier.model.replaceAll("_", " ")} · review below ${percent(s.classifier.threshold)}` : "not trained"}</Row>
              {s.vision && (
                <Row label="Receipt scanning">
                  {s.vision.enabled ? (
                    <>
                      {s.vision.model} <StatusPill status="good">Ready</StatusPill>
                    </>
                  ) : (
                    <span className="text-ink-3">
                      Off (set <code className="font-mono">VISION_MODEL</code> in <code className="font-mono">.env</code>)
                    </span>
                  )}
                </Row>
              )}
              <Row label="Questions answered (all accounts)">{s.questions_answered}</Row>
              {!s.llm.reachable && (
                <p className="mt-3 rounded-[10px] bg-warning-soft px-3 py-2 text-[13px]">
                  Start the model with <code className="font-mono">ollama serve</code> and{" "}
                  <code className="font-mono">ollama pull {s.llm.model}</code>. Dashboards and imports work without it.
                </p>
              )}
            </div>
          )}
        </Card>

        <Card title={<span className="flex items-center gap-2"><Database className="size-4 text-accent-ink" />Data</span>} subtitle={`Stored in ${s?.database ?? "the database"} on this computer`}>
          <p className="text-[14px] text-ink-2">
            Load the synthetic demo profile (Alex: three months of history, paycheques, goals and a GIC), or delete
            everything and start again.
          </p>
          <div className="mt-4 flex flex-wrap gap-2">
            <Button variant="secondary" icon={<Sparkles className="size-4" />} loading={busy === "demo"} onClick={() => reset(true)}>
              Load demo profile
            </Button>
            <Button variant="danger" icon={<RotateCcw className="size-4" />} onClick={() => setConfirmReset(true)}>
              Delete all data
            </Button>
          </div>
          <InlineError message={error} />
        </Card>

        <Card className="lg:col-span-2" title="AI accuracy and transparency" subtitle="Understand the strengths and limitations of automatic categorization">
          <details className="rounded-xl bg-surface-2 p-4">
            <summary className="cursor-pointer text-[14px] font-semibold">View model performance and technical details</summary>
            <div className="mt-5">
              <ModelCardSection />
            </div>
          </details>
        </Card>
      </div>

      <p className="mt-8 text-center text-[13px] text-ink-3">
        TaxBuddy is an educational capstone project by team DevAgents. It does not file taxes or give professional
        advice. All amounts are in Canadian dollars.
      </p>

      <Sheet
        open={confirmReset}
        onClose={() => setConfirmReset(false)}
        title="Delete all data?"
        subtitle="Accounts, transactions, paycheques, goals, budgets, alerts and your Ask Buddy history will be removed. This can't be undone. You stay signed in."
        footer={
          <>
            <Button variant="secondary" onClick={() => setConfirmReset(false)}>
              Cancel
            </Button>
            <Button variant="danger" loading={busy === "reset"} onClick={() => reset(false)}>
              Delete everything
            </Button>
          </>
        }
      >
        <InlineError message={error} />
      </Sheet>
    </>
  );
}
