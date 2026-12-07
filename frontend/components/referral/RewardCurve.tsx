import { AMBASSADOR_RATES, referralCountLabel } from '@/lib/referral';

import { smoothPath } from './curve';

interface Props {
  /** Successful referrals; the bar for it is highlighted (ten and above share the last bar), 0 highlights none. */
  selected: number;
  /** Makes the bars buttons. Without it the chart is read-only. */
  onSelect?: (referrals: number) => void;
  /** A tag over the highlighted bar, e.g. "You". */
  tag?: string;
  /** A shorter chart, for a side card. */
  compact?: boolean;
}

// The axis starts at 20% so the curve's shape is visible; the gridlines are labelled, so nothing is hidden.
const AXIS_MIN = 20;
const AXIS_MAX = 50;
const GRIDLINES = [50, 40, 30, 20];
const LAST = AMBASSADOR_RATES.length;

function heightOf(rate: number): number {
  return ((rate - AXIS_MIN) / (AXIS_MAX - AXIS_MIN)) * 100;
}

const CURVE = smoothPath(AMBASSADOR_RATES.map((rate, index) => [((index + 0.5) / LAST) * 100, 100 - heightOf(rate)]));

/** The ambassador reward rates as bars on their convex curve; bars up to the selected one are filled. */
export function RewardCurve({ selected, onSelect, tag, compact = false }: Props) {
  const current = Math.min(selected, LAST);
  const height = compact ? 'h-40 sm:h-44' : 'h-60 sm:h-72';
  return (
    // Room above the tallest bar for its value label, and for the tag when there is one.
    <div className={`grid grid-cols-[auto_1fr] gap-x-3 ${tag ? 'pt-14' : 'pt-6'}`}>
      <div aria-hidden className={`relative w-8 text-end text-xs font-semibold text-muted ${height}`}>
        {GRIDLINES.map((line) => (
          <span key={line} className="absolute end-0 -translate-y-1/2" style={{ top: `${100 - heightOf(line)}%` }}>
            {line}%
          </span>
        ))}
      </div>
      <div className={`relative ${height}`}>
        {GRIDLINES.map((line) => (
          <div
            key={line}
            aria-hidden
            className="absolute inset-x-0 border-t border-dashed border-line"
            style={{ top: `${100 - heightOf(line)}%` }}
          />
        ))}
        <ol role="list" className="absolute inset-0 grid grid-cols-10 items-end gap-1 sm:gap-2">
          {AMBASSADOR_RATES.map((rate, index) => {
            const bar = index + 1;
            const active = bar === current;
            const label = `${referralCountLabel(bar)} ${bar === 1 ? 'referral' : 'referrals'}: ${rate}%`;
            const barClasses = `relative block size-full rounded-t-md transition-colors duration-300 ease-snap sm:rounded-t-lg ${active ? 'bg-brand-strong' : bar < current ? 'bg-brand' : 'bg-brand-muted/60'}`;
            const value = (
              <span
                aria-hidden
                className={`absolute -top-6 left-1/2 -translate-x-1/2 text-[0.625rem] font-extrabold whitespace-nowrap sm:text-xs ${active ? 'text-brand-strong' : 'text-muted'}`}
              >
                {rate}%
              </span>
            );
            return (
              <li key={bar} className="relative" style={{ height: `${heightOf(rate)}%` }}>
                {active && tag && (
                  <span className="absolute -top-13 left-1/2 z-10 -translate-x-1/2 rounded-full bg-ink px-2 py-0.5 text-[0.625rem] font-bold whitespace-nowrap text-white sm:text-xs">
                    {tag}
                  </span>
                )}
                {onSelect ? (
                  <button
                    type="button"
                    onClick={() => onSelect(bar)}
                    aria-pressed={active}
                    aria-label={label}
                    className={`${barClasses} ${bar > current ? 'hover:bg-brand-muted' : ''}`}
                  >
                    {/* Taller than the bar itself near the axis, so every bar is an easy tap target. */}
                    <span aria-hidden className="absolute inset-x-0 -top-8 bottom-0" />
                    {value}
                  </button>
                ) : (
                  <span className={barClasses}>
                    <span className="sr-only">{label}</span>
                    {value}
                  </span>
                )}
              </li>
            );
          })}
        </ol>
        <svg
          viewBox="0 0 100 100"
          preserveAspectRatio="none"
          aria-hidden
          className="pointer-events-none absolute inset-0 size-full overflow-visible text-ink"
        >
          <path
            d={CURVE}
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            strokeDasharray="5 4"
            vectorEffect="non-scaling-stroke"
          />
        </svg>
      </div>
      <div
        aria-hidden
        className="col-start-2 mt-2 grid grid-cols-10 gap-1 text-center text-xs font-bold text-ink sm:gap-2 sm:text-sm"
      >
        {AMBASSADOR_RATES.map((_, index) => (
          <span key={index}>{referralCountLabel(index + 1)}</span>
        ))}
      </div>
      <p aria-hidden className="col-start-2 mt-1 text-center text-xs text-muted sm:text-sm">
        Successful referrals
      </p>
    </div>
  );
}
