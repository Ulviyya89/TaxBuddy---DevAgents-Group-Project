// Spending by category as ranked horizontal bars: one series, one colour, the value at each tip.

import { useState } from "react";

import { cad, percent, toNumber } from "../../lib/format";
import type { CategoryTotal } from "../../lib/types";

export function CategoryBars({
  data,
  limit = 7,
  onSelect,
}: {
  data: CategoryTotal[];
  limit?: number;
  onSelect?: (category: string) => void;
}) {
  const [active, setActive] = useState<string | null>(null);
  const total = data.reduce((sum, d) => sum + toNumber(d.amount), 0);
  const shown = data.slice(0, limit);
  const rest = data.slice(limit);
  const rows: (CategoryTotal & { aggregate?: boolean })[] = rest.length
    ? [
        ...shown,
        {
          category: `${rest.length} more`,
          amount: String(rest.reduce((s, d) => s + toNumber(d.amount), 0)),
          count: rest.reduce((s, d) => s + d.count, 0),
          aggregate: true,
        },
      ]
    : shown;
  const max = Math.max(...rows.map((d) => Math.max(toNumber(d.amount), 0)), 1);

  return (
    <ul className="flex flex-col gap-1.5" aria-label="Spending by category">
      {rows.map((d) => {
        const value = toNumber(d.amount);
        const share = total ? value / total : 0;
        const clickable = Boolean(onSelect && !d.aggregate);
        const detail = `${d.count} transaction${d.count === 1 ? "" : "s"} · ${percent(share)} of spending${clickable ? " · click to view" : ""}`;
        const inner = (
          <>
            <span className="truncate text-left text-[14px] text-ink group-hover:text-accent-ink">{d.category}</span>
            <span className="flex min-w-0 items-center gap-2">
              <span
                className="chart-mark h-3.5 min-w-[4px] rounded-r-[4px] bg-series-1 transition-[width] duration-500"
                style={{ width: `${Math.max((Math.max(value, 0) / max) * 70, 1.5)}%` }}
              />
              <span className="tabular shrink-0 whitespace-nowrap text-[13px] font-medium text-ink">{cad(value)}</span>
            </span>
          </>
        );
        return (
          <li
            key={d.category}
            className="relative"
            onMouseEnter={() => setActive(d.category)}
            onMouseLeave={() => setActive(null)}
          >
            {clickable ? (
              <button
                type="button"
                aria-label={`${d.category}: ${cad(value)}, ${detail}`}
                onFocus={() => setActive(d.category)}
                onBlur={() => setActive(null)}
                onClick={() => onSelect?.(d.category)}
                className="group -mx-2 grid w-[calc(100%+16px)] grid-cols-[minmax(100px,36%)_1fr] items-center gap-3 rounded-[10px] px-2 py-1.5 outline-none transition hover:bg-surface-2"
              >
                {inner}
              </button>
            ) : (
              <div
                tabIndex={0}
                aria-label={`${d.category}: ${cad(value)}, ${detail}`}
                onFocus={() => setActive(d.category)}
                onBlur={() => setActive(null)}
                className="group grid grid-cols-[minmax(100px,36%)_1fr] items-center gap-3 rounded-[10px] py-1.5 outline-none"
              >
                {inner}
              </div>
            )}
            {active === d.category && (
              <span
                role="tooltip"
                className="pointer-events-none absolute -top-8 right-0 z-10 rounded-[10px] bg-surface px-2.5 py-1.5 text-[12px] text-ink-2 shadow-lift"
              >
                {detail}
              </span>
            )}
          </li>
        );
      })}
    </ul>
  );
}
