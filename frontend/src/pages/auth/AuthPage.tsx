// Sign in, or create an account. Each account has its own profile and data.

import { ArrowRight, ShieldCheck } from "lucide-react";
import type { FormEvent } from "react";
import { useEffect, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router";

import { Button, Field, InlineError, TextInput } from "../../components/ui";
import { api } from "../../lib/api";
import { clearStoredConversations } from "../../lib/shell";

type Mode = "signin" | "signup";

const COPY: Record<Mode, { title: string; lead: string; submit: string; switchText: string; switchLink: string; switchTo: string }> = {
  signin: {
    title: "Welcome back",
    lead: "Sign in to see your money and your tax questions.",
    submit: "Sign in",
    switchText: "New to TaxBuddy?",
    switchLink: "Create an account",
    switchTo: "/signup",
  },
  signup: {
    title: "Create your account",
    lead: "Your accounts, transactions and questions are kept separate from everyone else's.",
    submit: "Create account",
    switchText: "Already have an account?",
    switchLink: "Sign in",
    switchTo: "/login",
  },
};

function safeNext(raw?: string): string {
  if (!raw || !raw.startsWith("/") || raw.startsWith("//")) return "/";
  if (raw.startsWith("/login") || raw.startsWith("/signup")) return "/";
  return raw;
}

export function AuthPage({ mode }: { mode: Mode }) {
  const navigate = useNavigate();
  const location = useLocation();
  const from = safeNext((location.state as { from?: string } | null)?.from);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();
  const copy = COPY[mode];

  useEffect(() => {
    setError(undefined);
    setPassword("");
  }, [mode]);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(undefined);
    try {
      if (mode === "signin") await api.signIn(email, password);
      else await api.signUp(email, password);
      clearStoredConversations();
      navigate(mode === "signup" ? "/welcome" : from, { replace: true });
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
      setBusy(false);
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
      <main className="enter relative w-full max-w-[440px] rounded-[28px] bg-surface p-8 shadow-lift sm:p-10">
        <img src="/favicon.svg" alt="" className="size-12 rounded-[14px] shadow-card" />
        <h1 className="mt-6 text-[28px] font-bold tracking-tight">{copy.title}</h1>
        <p className="mt-1 text-[15px] text-ink-2">{copy.lead}</p>

        <form onSubmit={submit} className="mt-7 flex flex-col gap-5">
          <Field label="Email">
            {(id) => (
              <TextInput
                id={id}
                type="email"
                required
                maxLength={254}
                autoComplete="email"
                value={email}
                onChange={(e) => {
                  setError(undefined);
                  setEmail(e.target.value);
                }}
              />
            )}
          </Field>
          <Field label="Password" hint={mode === "signup" ? "At least 8 characters." : undefined}>
            {(id, describedBy) => (
              <TextInput
                id={id}
                type="password"
                required
                minLength={mode === "signup" ? 8 : 1}
                maxLength={128}
                autoComplete={mode === "signup" ? "new-password" : "current-password"}
                aria-describedby={describedBy}
                value={password}
                onChange={(e) => {
                  setError(undefined);
                  setPassword(e.target.value);
                }}
              />
            )}
          </Field>
          <InlineError message={error} />
          <Button type="submit" size="lg" loading={busy} icon={<ArrowRight className="size-4" />}>
            {copy.submit}
          </Button>
        </form>

        <p className="mt-6 text-center text-[14px] text-ink-2">
          {copy.switchText}{" "}
          <Link to={copy.switchTo} state={location.state} className="font-medium text-accent-ink underline-offset-2 hover:underline">
            {copy.switchLink}
          </Link>
        </p>

        <div className="mt-7 flex items-start gap-2.5 rounded-[14px] bg-surface-2 p-3.5 text-[13px] text-ink-2">
          <ShieldCheck className="mt-0.5 size-4 shrink-0 text-good-ink" aria-hidden />
          <span>
            This is a student project. Use synthetic data only, and a password you don't use anywhere else.
          </span>
        </div>
      </main>
    </div>
  );
}
