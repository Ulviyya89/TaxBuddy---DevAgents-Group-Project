// Income vs spending per month: grouped columns on one axis, a hover/focus tooltip per month,
// a legend, and a table view (identity never rests on colour alone).

import { useLayoutEffect, useRef, useState } from "react";

import { cad, cadCompact, monthLabel, toNumber } from "../../lib/format";
import type { MonthTotal } from "../../lib/types";
import { SegmentedControl } from "../ui";

const HEIGHT = 220;
const PAD = { top: 12, right: 8, bottom: 28, left: 52 };
const BAR = 20; // ≤ 24px per the mark spec
const GAP = 2; // surface gap between the two touching columns

const SERIES = [
  { key: "income", label: "Income", color: "var(--series-1)" },
  { key: "spending", label: "Spending", color: "var(--series-2)" },
] as const;

function niceMax(value: number): number {
  if (value <= 0) return 100;
  const magnitude = 10 ** Math.floor(Math.log10(value));
  const step = [1, 2, 2.5, 5, 10].find((s) => s * magnitude * 4 >= value) ?? 10;
  return step * magnitude * 4;
}

/** A column with a 4px rounded data-end and a square base on the baseline. */
function column(x: number, y: number, width: number, height: number): string {
  if (height <= 0) return "";
  const r = Math.min(4, height, width / 2);
  const base = y + height;
  return `M${x},${base}V${y + r}Q${x},${y} ${x + r},${y}H${x + width - r}Q${x + width},${y} ${x + width},${y + r}V${base}Z`;
}

export function TrendChart({ data, title = "Income and spending by month" }: { data: MonthTotal[]; title?: string }) {
  const wrap = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(0);
  const [active, setActive] = useState<number | null>(null);
  const [view, setView] = useState<"chart" | "table">("chart");

  useLayoutEffect(() => {
    if (view !== "chart") return;
    const node = wrap.current;
    if (!node) return;
    setWidth(Math.max(280, node.clientWidth || 640));
    if (typeof ResizeObserver === "undefined") return;
    const observer = new ResizeObserver(([entry]) => setWidth(Math.max(280, entry.contentRect.width)));
    observer.observe(node);
    return () => observer.disconnect();
  }, [view]);

  const max = niceMax(Math.max(...data.flatMap((d) => [toNumber(d.income), toNumber(d.spending)]), 0));
  const plotW = width - PAD.left - PAD.right;
  const plotH = HEIGHT - PAD.top - PAD.bottom;
  const band = plotW / Math.max(data.length, 1);
  const y = (v: number) => PAD.top + plotH - (v / max) * plotH;
  const ticks = [0, 0.25, 0.5, 0.75, 1].map((t) => t * max);

  return (
    <figure className="m-0">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
        <figcaption className="sr-only">{title}</figcaption>
        <ul className="flex items-center gap-4 text-[13px] text-ink-2" aria-label="Legend">
          {SERIES.map((s) => (
            <li key={s.key} className="flex items-center gap-1.5">
              <span className="chart-mark size-2.5 rounded-[3px]" style={{ background: s.color }} aria-hidden />
              {s.label}
            </li>
          ))}
        </ul>
        <SegmentedControl
          label="Show as"
          value={view}
          onChange={setView}
          options={[
            { value: "chart", label: "Chart" },
            { value: "table", label: "Table" },
          ]}
        />
      </div>

      {view === "table" ? (
        <div className="overflow-x-auto">
          <table className="tabular w-full text-[14px]">
            <thead className="text-left text-[12px] text-ink-3">
              <tr>
                <th className="py-1.5 font-medium">Month</th>
                <th className="py-1.5 text-right font-medium">Income</th>
                <th className="py-1.5 text-right font-medium">Spending</th>
                <th className="py-1.5 text-right font-medium">Surplus</th>
              </tr>
            </thead>
            <tbody>
              {data.map((d) => (
                <tr key={d.month} className="border-t border-hairline">
                  <td className="py-2">{monthLabel(d.month)}</td>
                  <td className="py-2 text-right">{cad(d.income)}</td>
                  <td className="py-2 text-right">{cad(d.spending)}</td>
                  <td className="py-2 text-right">{cad(d.surplus, { signed: true })}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <div ref={wrap} className="relative w-full min-w-0" style={{ minHeight: HEIGHT }} onMouseLeave={() => setActive(null)}>
          {width > 0 && <svg width={width} height={HEIGHT} role="img" aria-label={title} className="block overflow-visible">
            {ticks.map((t) => (
              <g key={t}>
                <line x1={PAD.left} x2={width - PAD.right} y1={y(t)} y2={y(t)} stroke={t === 0 ? "var(--axis)" : "var(--grid)"} />
                <text x={PAD.left - 10} y={y(t)} dy="0.32em" textAnchor="end" className="tabular fill-ink-3 text-[12px]">
                  {cadCompact(t)}
                </text>
              </g>
            ))}
            {data.map((d, i) => {
              const center = PAD.left + band * i + band / 2;
              const values = [toNumber(d.income), toNumber(d.spending)];
              return (
                <g key={d.month}>
                  {active === i && (
                    <rect x={center - band / 2 + 4} y={PAD.top} width={band - 8} height={plotH} rx={8} fill="var(--surface-2)" />
                  )}
                  {values.map((v, s) => {
                    const x = center - BAR - GAP / 2 + s * (BAR + GAP);
                    return <path key={s} className="chart-mark" d={column(x, y(v), BAR, y(0) - y(v))} fill={SERIES[s].color} />;
                  })}
                  <text x={center} y={HEIGHT - 8} textAnchor="middle" className="fill-ink-2 text-[12px]">
                    {monthLabel(d.month, true)}
                  </text>
                  <rect
                    x={center - band / 2}
                    y={0}
                    width={band}
                    height={HEIGHT}
                    fill="transparent"
                    tabIndex={0}
                    role="button"
                    aria-label={`${monthLabel(d.month)}: income ${cad(d.income)}, spending ${cad(d.spending)}, surplus ${cad(d.surplus)}`}
                    onMouseEnter={() => setActive(i)}
                    onFocus={() => setActive(i)}
                    onBlur={() => setActive(null)}
                    className="outline-none"
                  />
                </g>
              );
            })}
          </svg>}
          {active !== null && data[active] && (
            <div
              role="tooltip"
              className="pointer-events-none absolute top-0 z-10 w-48 rounded-[12px] bg-surface p-3 text-[13px] shadow-lift"
              style={{
                left: Math.min(Math.max(PAD.left + band * active + band / 2 - 96, 0), width - 192),
              }}
            >
              <div className="mb-1.5 font-semibold">{monthLabel(data[active].month)}</div>
              {SERIES.map((s) => (
                <div key={s.key} className="flex items-center justify-between gap-3 py-0.5">
                  <span className="flex items-center gap-1.5 text-ink-2">
                    <span className="size-2 rounded-[2px]" style={{ background: s.color }} aria-hidden />
                    {s.label}
                  </span>
                  <span className="tabular font-medium">{cad(data[active][s.key])}</span>
                </div>
              ))}
              <div className="mt-1 flex justify-between border-t border-hairline pt-1.5">
                <span className="text-ink-2">Surplus</span>
                <span className="tabular font-semibold">{cad(data[active].surplus, { signed: true })}</span>
              </div>
            </div>
          )}
        </div>
      )}
    </figure>
  );
}
