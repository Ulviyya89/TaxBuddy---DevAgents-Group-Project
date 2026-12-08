// One whole split into parts (a pay stub: take-home pay and each deduction). Tall segmented bar:
// 28px, 4px corners, a 2px surface gap between parts, shares printed inside when they fit.

import { cad, percent, toNumber } from "../../lib/format";

const COLORS = ["var(--series-1)", "var(--series-2)", "var(--series-3)", "var(--series-4)", "var(--series-5)"];
// Label ink inside each fill (white on deep blue, near-black on bright fills) for WCAG AA ≥ 4.5:1.
const INK = ["#fff", "#0b0b0b", "#0b0b0b", "#0b0b0b", "#0b0b0b"];

export interface Part {
  label: string;
  amount: string | number;
}

export function SegmentedBar({ parts, label }: { parts: Part[]; label: string }) {
  const total = parts.reduce((sum, p) => sum + toNumber(p.amount), 0);
  const visible = parts.map((p, i) => ({ ...p, i, share: total ? toNumber(p.amount) / total : 0 })).filter((p) => p.share > 0);
  return (
    <figure className="m-0">
      <div className="flex h-7 w-full gap-[2px]" role="img" aria-label={`${label}: ${visible.map((p) => `${p.label} ${cad(p.amount)} (${percent(p.share)})`).join(", ")}`}>
        {visible.map((p) => (
          <div
            key={p.label}
            title={`${p.label}: ${cad(p.amount)} (${percent(p.share, 1)})`}
            className="chart-mark flex min-w-[3px] items-center overflow-hidden rounded-[4px] px-2 text-[12px] font-semibold"
            style={{ flexGrow: p.share, flexBasis: 0, background: COLORS[p.i % COLORS.length], color: INK[p.i % INK.length] }}
          >
            {p.share >= 0.09 && <span className="tabular whitespace-nowrap">{percent(p.share)}</span>}
          </div>
        ))}
      </div>
      <figcaption>
        <ul className="mt-3 flex flex-wrap gap-x-5 gap-y-1.5 text-[13px]" aria-label="Legend">
          {visible.map((p) => (
            <li key={p.label} className="flex items-center gap-1.5 text-ink-2">
              <span className="chart-mark size-2.5 rounded-[3px]" style={{ background: COLORS[p.i % COLORS.length] }} aria-hidden />
              {p.label}
              <span className="tabular font-medium text-ink">{cad(p.amount)}</span>
            </li>
          ))}
        </ul>
      </figcaption>
    </figure>
  );
}
