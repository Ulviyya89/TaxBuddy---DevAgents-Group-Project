// Tax Learning Centre: questions answered only from official CRA and Ontario pages, with every
// source linked, or an honest "no official source found".

import { BookOpen, ExternalLink, FileText, GraduationCap, HandHeart, Landmark, Plane, RotateCcw } from "lucide-react";
import type { ReactNode } from "react";
import { useEffect, useRef } from "react";
import { useSearchParams } from "react-router";

import { Button, Card, ErrorState, PageHeader, Pill, Skeleton } from "../../components/ui";
import { api } from "../../lib/api";
import { useApi } from "../../lib/useApi";
import { Composer, TAX_THREAD_KEY, Thinking, useConversation } from "../ask/AskBuddyPage";
import { AnswerCard, ProgressiveAnswerCard } from "../ask/AnswerCard";

const TOPICS: { icon: ReactNode; title: string; question: string }[] = [
  { icon: <FileText />, title: "My T4 slip", question: "What does box 14 on my T4 slip mean?" },
  { icon: <FileText />, title: "T4A slips", question: "Why did I get a T4A slip?" },
  { icon: <GraduationCap />, title: "Tuition credits", question: "What can I claim on line 32300 for tuition?" },
  { icon: <Plane />, title: "International students", question: "Do international students have to file a tax return?" },
  { icon: <Landmark />, title: "Ontario Trillium Benefit", question: "Who can get the Ontario Trillium Benefit?" },
  { icon: <BookOpen />, title: "Filing for the first time", question: "How do I file taxes for the first time?" },
  { icon: <HandHeart />, title: "Free tax clinics", question: "Can I get free help filing my taxes?" },
];

export default function TaxCentrePage() {
  const { turns, busy, ask, clear } = useConversation(TAX_THREAD_KEY);
  const sources = useApi(api.taxSources);
  const status = useApi(api.status);
  const [params, setParams] = useSearchParams();
  const asked = useRef(false);

  useEffect(() => {
    const q = params.get("q");
    if (q && !asked.current) {
      asked.current = true;
      setParams({}, { replace: true });
      void ask(q);
    }
  }, [params, setParams, ask]);

  const end = useRef<HTMLDivElement>(null);

  useEffect(() => {
    end.current?.scrollIntoView?.({ behavior: "smooth", block: "end" });
  }, [turns]);
  return (
    <>
      <PageHeader
        title="Tax Learning Centre"
        subtitle="Understand Canadian and Ontario taxes with guidance from official government sources."
        actions={turns.length > 0 && <Button variant="secondary" size="sm" icon={<RotateCcw className="size-3.5" />} disabled={busy} onClick={clear}>New chat</Button>}
      />
      <div className="grid min-w-0 gap-6 2xl:grid-cols-[minmax(0,1fr)_280px]">
        <div className="flex min-h-[70dvh] min-w-0 flex-col gap-5">
          {turns.length > 0 ? (
            <div className="flex min-w-0 flex-col gap-6" aria-live="polite">
              {turns.map((turn, i) => (
                <div key={i} className="flex min-w-0 flex-col gap-3">
                  <p className="ml-auto max-w-[85%] break-words rounded-[20px] rounded-br-md bg-accent px-4 py-3 text-[15px] text-white">
                    {turn.question}
                  </p>
                  
                  {turn.response ? (
                    <AnswerCard response={turn.response} model={status.data?.llm.model} sourceCount={sources.data?.length} />
                  ) : turn.error ? (
                    <p role="alert" className="rounded-xl bg-critical-soft p-4 text-critical-ink">{turn.error}</p>
                  ) : turn.progress ? (
                    <ProgressiveAnswerCard progress={turn.progress} model={status.data?.llm.model} sourceCount={sources.data?.length} />
                  ) : (
                    <Thinking />
                  )}
                </div>
              ))}
            </div>
          ) : (
            <div>
              <h2 className="mb-3 text-[17px] font-semibold">Start with a topic</h2>
              <ul className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
                {TOPICS.map((t) => (
                  <li key={t.title}>
                    <button onClick={() => ask(t.question)}
                      className="flex h-full w-full flex-col items-start gap-2 rounded-[16px] bg-surface p-4 text-left shadow-card transition hover:shadow-lift">
                      <span className="grid size-9 place-items-center rounded-[11px] bg-accent-soft text-accent-ink [&>svg]:size-[18px]">{t.icon}</span>
                      <span className="text-[15px] font-semibold">{t.title}</span>
                      <span className="text-[13px] text-ink-2">{t.question}</span>
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          )}
          <div className="sticky bottom-0 z-10 mt-auto bg-bg/95 py-3 backdrop-blur">
            <Composer busy={busy} onAsk={ask} placeholder="Ask Buddy a tax question or follow-up..." />
          </div>
          <div ref={end} className="h-px" />
          <p className="text-[13px] text-ink-3">
            TaxBuddy teaches; it doesn't file taxes or give professional advice. If no official page answers your
            question, it says so instead of guessing.
          </p>
        </div>

        <Card title="Official sources" subtitle="Trusted government resources" className="h-fit min-w-0">
          {sources.error ? (
            <ErrorState message={sources.error} onRetry={sources.reload} />
          ) : sources.data ? (
            <ul className="flex flex-col divide-y divide-hairline">
              {sources.data.map((s) => (
                <li key={s.id}>
                  <a href={s.url} target="_blank" rel="noreferrer" className="group flex items-start gap-2 py-2.5">
                    <span className="min-w-0 flex-1">
                      <span className="block text-[13px] font-medium group-hover:text-accent-ink">{s.title.replaceAll("â€“", "–").replaceAll("â€”", "—")}</span>
                      <Pill className="mt-1">{s.publisher}</Pill>
                    </span>
                    <ExternalLink className="mt-0.5 size-3.5 shrink-0 text-ink-3" aria-hidden />
                  </a>
                </li>
              ))}
            </ul>
          ) : (
            <Skeleton className="h-64" />
          )}
        </Card>
      </div>
    </>
  );
}
