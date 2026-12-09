// First run: explore with the synthetic demo profile, or set up a name and a first account.

import { ArrowLeft, ArrowRight, GraduationCap, LineChart, LogOut, MessageCircle, ShieldCheck, Sparkles } from "lucide-react";
import type { FormEvent, ReactNode } from "react";
import { useState } from "react";
import { useNavigate } from "react-router";

import { Button, Field, InlineError, Select, TextInput } from "../components/ui";
import { api } from "../lib/api";
import { clearStoredConversations, useShell } from "../lib/shell";
import type { AccountKind } from "../lib/types";

function Feature({ icon, title, text }: { icon: ReactNode; title: string; text: string }) {
  return (
    <li className="flex gap-3.5">
      <span className="mt-0.5 grid size-9 shrink-0 place-items-center rounded-[11px] bg-accent-soft text-accent-ink">{icon}</span>
      <span>
        <span className="block text-[15px] font-semibold">{title}</span>
        <span className="block text-[14px] text-ink-2">{text}</span>
      </span>
    </li>
  );
}

export function Onboarding() {
  const navigate = useNavigate();
  const { email, setProfile, refreshBadges } = useShell();
  const [step, setStep] = useState<"welcome" | "setup">("welcome");
  const [busy, setBusy] = useState<"demo" | "setup" | "signout" | null>(null);
  const [error, setError] = useState<string>();
  const [name, setName] = useState("");
  const [account, setAccount] = useState({ name: "Chequing", kind: "chequing" as AccountKind, balance: "" });

  // An error belongs to the step that raised it, so moving between steps clears it.
  function goTo(next: "welcome" | "setup") {
    setError(undefined);
    setStep(next);
  }

  async function signOut() {
    setBusy("signout");
    setError(undefined);
    try {
      await api.signOut();
      clearStoredConversations();
      navigate("/login", { replace: true });
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
      setBusy(null);
    }
  }

  async function useDemo() {
    setBusy("demo");
    setError(undefined);
    try {
      await api.seedDemo();
      setProfile(await api.profile());
      refreshBadges();
      navigate("/", { replace: true });
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
      setBusy(null);
    }
  }

  async function finishSetup(event: FormEvent) {
    event.preventDefault();
    setBusy("setup");
    setError(undefined);
    try {
      await api.createAccount({ name: account.name, kind: account.kind, balance: account.balance || "0" });
      setProfile(await api.updateProfile({ display_name: name.trim(), onboarded: true }));
      navigate("/transactions?import=1", { replace: true });
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
      setBusy(null);
    }
  }

  return (
    <div className="relative grid min-h-dvh place-items-center overflow-hidden px-5 py-12">
      <div
        aria-hidden
        className="pointer-events-none absolute inset-0 opacity-70"
        style={{
          background:
            "radial-gradient(60% 50% at 20% 10%, var(--accent-soft), transparent 70%), radial-gradient(50% 40% at 90% 90%, color-mix(in srgb, var(--series-3) 14%, transparent), transparent 70%)",
        }}
      />
      <main className="enter relative w-full max-w-[640px] rounded-[28px] border border-hairline bg-surface p-8 shadow-lift sm:p-10">
        {step === "welcome" ? (
          <>
            <img src="/favicon.svg" alt="" className="size-20 rounded-[20px] shadow-card" />
            <h1 className="mt-6 text-[clamp(30px,5vw,40px)] leading-[1.08] font-bold tracking-[-0.03em]">
              Your money and your taxes, made clear.
            </h1>
            <p className="mt-3 text-[17px] text-ink-2">
              TaxBuddy helps newcomers, students and young workers in Ontario see where their money goes and learn
              how Canadian tax works.
            </p>
            <ul className="mt-8 flex flex-col gap-5">
              <Feature
                icon={<LineChart className="size-[18px]" />}
                title="See your month at a glance"
                text="Import a bank CSV. Spending is categorized, transfers and subscriptions are found for you."
              />
              <Feature
                icon={<MessageCircle className="size-[18px]" />}
                title="Ask Buddy about your spending"
                text="Answers come from exact calculations, and show which tool was used and why."
              />
              <Feature
                icon={<GraduationCap className="size-[18px]" />}
                title="Learn tax from official sources"
                text="T4, T4A, T2202, tuition credits and Ontario benefits, with a link to every source."
              />
            </ul>
            <div className="mt-8 flex items-start gap-2.5 rounded-[14px] bg-surface-2 p-3.5 text-[13px] text-ink-2">
              <ShieldCheck className="mt-0.5 size-4 shrink-0 text-good-ink" aria-hidden />
              <span>
                This is a student project. Use synthetic data only: never enter a SIN, bank password or real
                statement. TaxBuddy teaches; it doesn't file taxes or give professional advice.
              </span>
            </div>
            <InlineError message={error} />
            <div className="mt-8 flex flex-col gap-2.5 sm:flex-row">
              <Button size="lg" className="flex-1" loading={busy === "demo"} icon={<Sparkles className="size-4" />} onClick={useDemo}>
                Explore with demo data
              </Button>
              <Button size="lg" variant="secondary" className="flex-1" disabled={busy !== null} onClick={() => goTo("setup")}>
                Set up my account
              </Button>
            </div>
          </>
        ) : (
          <form onSubmit={finishSetup} className="flex flex-col gap-5">
            <button
              type="button"
              onClick={() => goTo("welcome")}
              className="-ml-1 inline-flex w-fit items-center gap-1 rounded-full px-1 text-[14px] font-medium text-accent-ink"
            >
              <ArrowLeft className="size-4" aria-hidden /> Back
            </button>
            <div>
              <h1 className="text-[28px] font-bold tracking-tight">Let's set you up</h1>
              <p className="mt-1 text-[15px] text-ink-2">
                Add the account you'll import first. You can add savings, GICs and more later.
              </p>
            </div>
            <Field label="What should we call you?" hint="A first name or nickname. Optional.">
              {(id, describedBy) => (
                <TextInput id={id} aria-describedby={describedBy} value={name} maxLength={80} autoComplete="given-name"
                  onChange={(e) => setName(e.target.value)} placeholder="Alex" />
              )}
            </Field>
            <div className="grid gap-4 sm:grid-cols-2">
              <Field label="Account name">
                {(id) => (
                  <TextInput id={id} required maxLength={60} value={account.name}
                    onChange={(e) => setAccount({ ...account, name: e.target.value })} />
                )}
              </Field>
              <Field label="Type">
                {(id) => (
                  <Select id={id} value={account.kind} onChange={(e) => setAccount({ ...account, kind: e.target.value as AccountKind })}>
                    <option value="chequing">Chequing</option>
                    <option value="savings">Savings</option>
                    <option value="credit">Credit card</option>
                  </Select>
                )}
              </Field>
            </div>
            <Field label="Current balance (CAD)" hint="From your banking app. Leave blank for 0.">
              {(id, describedBy) => (
                <TextInput id={id} aria-describedby={describedBy} inputMode="decimal" placeholder="0.00"
                  pattern="-?[0-9]+(\.[0-9]{1,2})?" title="A number with up to two decimals"
                  value={account.balance} onChange={(e) => setAccount({ ...account, balance: e.target.value })} />
              )}
            </Field>
            <InlineError message={error} />
            <Button type="submit" size="lg" loading={busy === "setup"} icon={<ArrowRight className="size-4" />}>
              Continue to import
            </Button>
          </form>
        )}
        <div className="mt-6 flex items-center justify-between gap-3 border-t border-hairline pt-4 text-[13px] text-ink-2">
          <span className="min-w-0 truncate">
            Signed in as <span className="font-medium text-ink">{email}</span>
          </span>
          <button
            type="button"
            disabled={busy !== null}
            onClick={signOut}
            className="inline-flex shrink-0 items-center gap-1.5 font-medium text-accent-ink hover:underline disabled:opacity-45"
          >
            <LogOut className="size-3.5" aria-hidden />
            Sign out
          </button>
        </div>
      </main>
    </div>
  );
}
