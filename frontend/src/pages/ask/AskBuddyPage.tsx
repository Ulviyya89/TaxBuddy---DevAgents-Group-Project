// Ask Buddy: questions about your own money. The agent picks a calculation tool; every answer
// shows the tool, the reason and the computed figures.

import { ArrowUp, MessageCircle, RotateCcw } from "lucide-react";
import type { FormEvent } from "react";
import { useEffect, useRef, useState } from "react";

import { Button, PageHeader, cx } from "../../components/ui";
import { api } from "../../lib/api";
import type { AgentResponse } from "../../lib/types";
import { useApi } from "../../lib/useApi";
import { AnswerCard, ProgressiveAnswerCard } from "./AnswerCard";
import type { TurnProgress } from "./AnswerCard";

export const SUGGESTIONS = [
  "How much did I spend on groceries last month?",
  "How much could I save?",
  "What subscriptions am I paying for?",
  "What was my surplus in October 2026?",
];

interface Turn {
  question: string;
  progress?: TurnProgress;
  response?: AgentResponse;
  error?: string;
}

export const ASK_THREAD_KEY = "taxbuddy-ask-thread";
export const TAX_THREAD_KEY = "taxbuddy-tax-thread";

export function clearStoredConversations() {
  try {
    sessionStorage.removeItem(ASK_THREAD_KEY);
    sessionStorage.removeItem(TAX_THREAD_KEY);
  } catch {
    // Ignore storage access errors in restricted environments.
  }
}

export function useConversation(storeKey: string) {
  const [turns, setTurns] = useState<Turn[]>(() => {
    try {
      return JSON.parse(sessionStorage.getItem(storeKey) ?? "[]") as Turn[];
    } catch {
      return [];
    }
  });
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    try {
      sessionStorage.setItem(storeKey, JSON.stringify(turns.filter((t) => t.response || t.error)));
    } catch {
      // Ignore quota / storage errors.
    }
  }, [turns, storeKey]);

  async function ask(question: string) {
    const text = question.trim();
    if (!text || busy) return;
    setBusy(true);
    setTurns((t) => [...t, { question: text, progress: { stage: "routing" } }]);
    try {
      const history = turns
        .filter(t => t.response && !t.error)
        .slice(-4)
        .map(t => ({
          question: t.question.slice(0, 1000),
          answer: (t.response?.answer ?? "").slice(0, 1500),
        }));

      const response = await api.askStream(text, (event) => {
        setTurns((t) =>
          t.map((turn, i) => {
            if (i !== t.length - 1) return turn;
            if (event.type === "status") return { ...turn, progress: { stage: "routing" } };
            if (event.type === "routed") {
              return {
                ...turn,
                progress: { stage: "calculating", tool: event.tool, prompt_version: event.prompt_version },
              };
            }
            if (event.type === "tool_result") {
              return {
                ...turn,
                progress: {
                  ...turn.progress,
                  stage: "writing",
                  data: event.data,
                  sources: event.sources,
                  no_match: event.no_match,
                },
              };
            }
            return { ...turn, response: event.response, progress: undefined };
          }),
        );
      }, history);
      setTurns((t) => t.map((turn, i) => (i === t.length - 1 ? { ...turn, response, progress: undefined } : turn)));
    } catch (err) {
      const error = err instanceof Error ? err.message : String(err);
      setTurns((t) => t.map((turn, i) => (i === t.length - 1 ? { ...turn, error, progress: undefined } : turn)));
    } finally {
      setBusy(false);
    }
  }

  return { turns, busy, ask, clear: () => setTurns([]) };
}

export function Thinking() {
  return (
    <div role="status" className="flex items-center gap-3 rounded-[20px] bg-surface px-5 py-4 shadow-card">
      <span className="flex gap-1" aria-hidden>
        {[0, 1, 2].map((i) => (
          <span key={i} className="size-2 animate-bounce rounded-full bg-accent" style={{ animationDelay: `${i * 120}ms` }} />
        ))}
      </span>
      <span className="text-[14px] text-ink-2">Buddy is working on your answer…</span>
    </div>
  );
}

export function Composer({ busy, onAsk, placeholder }: { busy: boolean; onAsk: (q: string) => void; placeholder: string }) {
  const [text, setText] = useState("");
  const inputRef = useRef<HTMLTextAreaElement>(null);
  function submit(event: FormEvent) {
    event.preventDefault();
    if (busy || !text.trim()) return;
    onAsk(text);
    setText("");
    if (inputRef.current) inputRef.current.style.height = "";
  }
  return (
    <form onSubmit={submit} className="flex items-end gap-2 rounded-[22px] border border-hairline-strong bg-surface p-1.5 pl-4 shadow-card focus-within:border-accent focus-within:ring-4 focus-within:ring-accent-soft">
      <label htmlFor="composer" className="sr-only">Your question</label>
      <textarea
        ref={inputRef}
        id="composer"
        rows={1}
        maxLength={1000}
        value={text}
        placeholder={placeholder}
        onChange={(e) => {
          setText(e.target.value);
          e.target.style.height = "auto";
          e.target.style.height = `${Math.min(e.target.scrollHeight, 128)}px`;
        }}
        onKeyDown={(e) => {
          if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) submit(e);
        }}
        className="max-h-32 min-h-9 min-w-0 flex-1 resize-none overflow-y-auto bg-transparent py-2 text-[15px] leading-snug outline-none placeholder:truncate placeholder:text-ink-3"
      />
      <button
        type="submit"
        disabled={busy || !text.trim()}
        aria-label="Ask"
        className="grid size-9 shrink-0 place-items-center rounded-full bg-accent text-white transition disabled:opacity-35"
      >
        <ArrowUp className="size-5" />
      </button>
    </form>
  );
}

export default function AskBuddyPage() {
  const { turns, busy, ask, clear } = useConversation(ASK_THREAD_KEY);
  const status = useApi(api.status);
  const end = useRef<HTMLDivElement>(null);

  useEffect(() => {
    end.current?.scrollIntoView?.({ behavior: "smooth", block: "end" });
  }, [turns]);

  return (
    <div className="mx-auto flex min-h-[75dvh] w-full min-w-0 max-w-4xl flex-col">
      <PageHeader
        title="Ask Buddy"
        subtitle="Understand your spending, discover insights and feel more confident about your money."
        actions={turns.length > 0 && <Button variant="secondary" size="sm" icon={<RotateCcw className="size-3.5" />} disabled={busy} onClick={clear}>New chat</Button>}
      />
      {status.data && !status.data.llm.reachable && (
        <p className="mb-4 rounded-[14px] bg-warning-soft px-4 py-3 text-[14px]">
          The language model isn't running, so Buddy can't answer yet. Start it with{" "}
          <code className="font-mono">ollama serve</code>; your dashboard works without it.
        </p>
      )}

      {turns.length === 0 ? (
        <div className="flex flex-col items-center py-10 text-center">
          <span className="grid size-16 place-items-center rounded-[20px] bg-accent text-white shadow-lift">
            <MessageCircle className="size-8" aria-hidden />
          </span>
          <h2 className="mt-5 text-[22px] font-semibold tracking-tight">Let's talk about your money.</h2>
          <p className="mt-1 max-w-md text-[14px] text-ink-2">
            Ask me about your spending, income, savings or subscriptions. I'm here to help you make sense of your finances.
          </p>
          <ul className="mt-6 grid w-full gap-2 sm:grid-cols-2">
            {SUGGESTIONS.map((s) => (
              <li key={s}>
                <button onClick={() => ask(s)} className="h-full w-full rounded-[14px] bg-surface p-3.5 text-left text-[14px] font-medium shadow-card transition hover:shadow-lift">
                  {s}
                </button>
              </li>
            ))}
          </ul>
        </div>
      ) : (
        <div className="flex flex-col gap-5 pb-4" aria-live="polite">
          {turns.map((turn, i) => (
            <div key={i} className="flex flex-col gap-3">
              <p className="ml-auto max-w-[85%] rounded-[20px] rounded-br-[6px] bg-accent px-4 py-2.5 text-[15px] text-white">{turn.question}</p>
              {turn.response ? (
                <AnswerCard response={turn.response} model={status.data?.llm.model} onFollowUp={ask} />
              ) : turn.error ? (
                <p role="alert" className="rounded-[16px] bg-critical-soft px-4 py-3 text-[14px] text-critical-ink">{turn.error}</p>
              ) : turn.progress ? (
                <ProgressiveAnswerCard progress={turn.progress} model={status.data?.llm.model} />
              ) : (
                <Thinking />
              )}
            </div>
          ))}
        </div>
      )}
      <div className={cx("sticky bottom-0 -mx-2 bg-bg/95 px-2 pt-3 pb-4 backdrop-blur", turns.length === 0 ? "mt-auto" : "mt-auto")}>
        <Composer busy={busy} onAsk={ask} placeholder="Ask Buddy anything about your finances…" />
        <p className="mt-2 text-center text-[13px] text-ink-3">For tax rules, use the Tax Learning Centre. Buddy can still make mistakes; check the figures it shows.</p>
      </div>
      <div ref={end} className="h-px" />
    </div>
  );
}
