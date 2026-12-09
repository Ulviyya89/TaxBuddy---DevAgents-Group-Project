
// 💬 ASK BUDDY — Your friendly personal finance companion!
// Ask questions about your money and let Buddy do the calculations.
// No random guesses here! Every answer comes from your financial records.
//
// The agent chooses the right calculation tool and shows:
// 1. Which tool was used.
// 2. Why that tool was selected.
// 3. The figures behind the answer.

import { ArrowUp, MessageCircle, RotateCcw } from "lucide-react";
import type { FormEvent } from "react";
import { useEffect, useRef, useState } from "react";

import { Button, PageHeader, cx } from "../../components/ui";
import { api } from "../../lib/api";
import { ASK_THREAD_KEY, TAX_THREAD_KEY, clearStoredConversations } from "../../lib/shell";
import type { AgentResponse } from "../../lib/types";
import { useApi } from "../../lib/useApi";
import { AnswerCard, ProgressiveAnswerCard } from "./AnswerCard";
import type { TurnProgress } from "./AnswerCard";

// 🔑 Keep conversation keys available to other parts of the application.
export { ASK_THREAD_KEY, TAX_THREAD_KEY, clearStoredConversations };

// 💡 Some quick questions to help users get started.
export const SUGGESTIONS = [
  "How much did I spend on groceries last month?",
  "How much can I realistically save?",
  "Which subscriptions am I currently paying for?",
  "What was my surplus in October 2026?",
];

// 📝 Each conversation turn stores the question and its progress.
// We also keep the response or error once the request finishes.
interface Turn {
  question: string;
  progress?: TurnProgress;
  response?: AgentResponse;
  error?: string;
}

// 🧠 CONVERSATION MANAGER
// Handles questions, responses, conversation history and loading states.
export function useConversation(storeKey: string) {
  const [turns, setTurns] = useState<Turn[]>(() => {
    try {
      // Restore previous conversations when the page is opened.
      return JSON.parse(sessionStorage.getItem(storeKey) ?? "[]") as Turn[];
    } catch {
      // No worries if session storage is empty or unavailable.
      return [];
    }
  });

  const [busy, setBusy] = useState(false);

  // 💾 Save completed conversations so users can revisit their questions.
  useEffect(() => {
    try {
      sessionStorage.setItem(
        storeKey,
        JSON.stringify(turns.filter((t) => t.response || t.error))
      );
    } catch {
      // Ignore storage errors and keep the conversation running.
    }
  }, [turns, storeKey]);

  // 🚀 Send a question to Buddy and collect its streamed response.
  async function ask(question: string) {
    const text = question.trim();

    // Prevent empty questions or multiple requests at once.
    if (!text || busy) return;

    setBusy(true);

    // Show the question immediately while Buddy starts working.
    setTurns((t) => [...t, { question: text, progress: { stage: "routing" } }]);

    try {
      // 📚 Give Buddy a little context from the last four conversations.
      const history = turns
        .filter(t => t.response && !t.error)
        .slice(-4)
        .map(t => ({
          question: t.question.slice(0, 1000),
          answer: (t.response?.answer ?? "").slice(0, 1500),
        }));

      // 🔄 Stream the response instead of making users wait for everything.
      const response = await api.askStream(text, (event) => {
        setTurns((t) =>
          t.map((turn, i) => {
            // Only update the latest question.
            if (i !== t.length - 1) return turn;

            // Step 1: Buddy is deciding which tool to use.
            if (event.type === "status") {
              return { ...turn, progress: { stage: "routing" } };
            }

            // Step 2: A calculation tool has been selected.
            if (event.type === "routed") {
              return {
                ...turn,
                progress: {
                  stage: "calculating",
                  tool: event.tool,
                  prompt_version: event.prompt_version
                },
              };
            }

            // Step 3: The calculation is complete.
            // Buddy is now preparing an understandable explanation.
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

            // 🎉 Final answer received!
            return { ...turn, response: event.response, progress: undefined };
          }),
        );
      }, history);

      // Save the completed response.
      setTurns((t) =>
        t.map((turn, i) =>
          i === t.length - 1
            ? { ...turn, response, progress: undefined }
            : turn
        )
      );

    } catch (err) {
      // 😬 Something went wrong? Show a helpful error message.
      const error = err instanceof Error ? err.message : String(err);

      setTurns((t) =>
        t.map((turn, i) =>
          i === t.length - 1
            ? { ...turn, error, progress: undefined }
            : turn
        )
      );

    } finally {
      // Buddy is ready for the next question!
      setBusy(false);
    }
  }

  return { turns, busy, ask, clear: () => setTurns([]) };
}

// ⏳ A friendly loading indicator while Buddy works.
export function Thinking() {
  return (
    <div role="status" className="flex items-center gap-3 rounded-[20px] bg-surface px-5 py-4 shadow-card">
      <span className="flex gap-1" aria-hidden>
        {[0, 1, 2].map((i) => (
          <span
            key={i}
            className="size-2 animate-bounce rounded-full bg-accent"
            style={{ animationDelay: `${i * 120}ms` }}
          />
        ))}
      </span>
      <span className="text-[14px] text-ink-2">
        Buddy is working on your answer…
      </span>
    </div>
  );
}

// ✍️ QUESTION COMPOSER
// This is where users type and send their questions.
export function Composer({
  busy,
  onAsk,
  placeholder
}: {
  busy: boolean;
  onAsk: (q: string) => void;
  placeholder: string
}) {
  const [text, setText] = useState("");
  const inputRef = useRef<HTMLTextAreaElement>(null);

  function submit(event: FormEvent) {
    event.preventDefault();

    if (busy || !text.trim()) return;

    onAsk(text);
    setText("");

    // Reset the text box height after sending a question.
    if (inputRef.current) inputRef.current.style.height = "";
  }

  return (
    <form
      onSubmit={submit}
      className="flex items-end gap-2 rounded-[22px] border border-hairline-strong bg-surface p-1.5 pl-4 shadow-card focus-within:border-accent focus-within:ring-4 focus-within:ring-accent-soft"
    >
      <label htmlFor="composer" className="sr-only">
        Your question
      </label>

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
          // Press Enter to send; Shift + Enter creates a new line.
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

// 🏦 ASK BUDDY PAGE
// Brings together the welcome screen, conversation history,
// loading states, answers and question input.
export default function AskBuddyPage() {
  const { turns, busy, ask, clear } = useConversation(ASK_THREAD_KEY);
  const status = useApi(api.status);
  const end = useRef<HTMLDivElement>(null);

  // 📜 Automatically scroll down when a new message arrives.
  useEffect(() => {
    end.current?.scrollIntoView?.({ behavior: "smooth", block: "end" });
  }, [turns]);

  return (
    <div className="mx-auto flex min-h-[75dvh] w-full min-w-0 max-w-4xl flex-col">

      <PageHeader
        title="Ask Buddy"
        subtitle="Get a clearer picture of your income, spending, subscriptions and savings. Buddy uses your financial records to calculate answers you can understand and act on."
        actions={
          turns.length > 0 && (
            <Button
              variant="secondary"
              size="sm"
              icon={<RotateCcw className="size-3.5" />}
              disabled={busy}
              onClick={clear}
            >
              New chat
            </Button>
          )
        }
      />

      {/* ⚠️ Let users know if the language model isn't available. */}
      {status.data && !status.data.llm.reachable && (
        <p className="mb-4 rounded-[14px] bg-warning-soft px-4 py-3 text-[14px]">
          The language model isn't running, so Buddy can't answer yet.
          Start it with{" "}
          <code className="font-mono">ollama serve</code>;
          your dashboard works without it.
        </p>
      )}

      {/* 🌟 WELCOME SCREEN — shown when there are no conversations yet. */}
      {turns.length === 0 ? (
        <div className="flex flex-col items-center py-10 text-center">

          <span className="grid size-16 place-items-center rounded-[20px] bg-accent text-white shadow-lift">
            <MessageCircle className="size-8" aria-hidden />
          </span>

          <h2 className="mt-5 text-[22px] font-semibold tracking-tight">
            Your Money, Your Questions.
          </h2>

          <p className="mt-1 max-w-md text-[14px] text-ink-2">
            Have questions about your finances? Ask Buddy about your
            spending habits, income, savings goals or subscriptions.
            Let's make managing your money a little easier.
          </p>

          {/* 💡 Click a suggestion to send it directly to Buddy. */}
          <ul className="mt-6 grid w-full gap-2 sm:grid-cols-2">
            {SUGGESTIONS.map((s) => (
              <li key={s}>
                <button
                  onClick={() => ask(s)}
                  className="h-full w-full rounded-[14px] bg-surface p-3.5 text-left text-[14px] font-medium shadow-card transition hover:shadow-lift"
                >
                  {s}
                </button>
              </li>
            ))}
          </ul>
        </div>

      ) : (

        // 💬 CONVERSATION VIEW — display questions and Buddy's responses.
        <div className="flex flex-col gap-5 pb-4" aria-live="polite">
          {turns.map((turn, i) => (
            <div key={i} className="flex flex-col gap-3">

              {/* The user's question. */}
              <p className="ml-auto max-w-[85%] rounded-[20px] rounded-br-[6px] bg-accent px-4 py-2.5 text-[15px] text-white">
                {turn.question}
              </p>

              {/* Show the appropriate state for each conversation turn. */}
              {turn.response ? (
                // ✅ Completed answer.
                <AnswerCard
                  response={turn.response}
                  model={status.data?.llm.model}
                  onFollowUp={ask}
                />
              ) : turn.error ? (
                // ❌ Something went wrong.
                <p
                  role="alert"
                  className="rounded-[16px] bg-critical-soft px-4 py-3 text-[14px] text-critical-ink"
                >
                  {turn.error}
                </p>
              ) : turn.progress ? (
                // 🔄 Show Buddy's progress while calculating.
                <ProgressiveAnswerCard
                  progress={turn.progress}
                  model={status.data?.llm.model}
                />
              ) : (
                // ⏳ Still waiting for a response.
                <Thinking />
              )}

            </div>
          ))}
        </div>
      )}

      {/* 📩 Keep the question box accessible at the bottom of the page. */}
      <div
        className={cx(
          "sticky bottom-0 -mx-2 bg-bg/95 px-2 pt-3 pb-4 backdrop-blur",
          turns.length === 0 ? "mt-auto" : "mt-auto"
        )}
      >
        <Composer
          busy={busy}
          onAsk={ask}
          placeholder="What would you like to know about your money?"
        />

        <p className="mt-2 text-center text-[13px] text-ink-3">
          Need help understanding tax rules? Visit the Tax Learning Centre.
          Buddy uses your financial records to provide answers, but always
          double-check important figures.
        </p>
      </div>

      {/* 🎯 Scroll target for the automatic conversation scrolling. */}
      <div ref={end} className="h-px" />

    </div>
  );
}
