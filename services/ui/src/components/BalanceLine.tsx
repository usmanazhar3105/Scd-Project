import React, { useEffect, useState } from 'react';
import { DIMENSIONS, DimensionKey, Scores, points } from '../domain/verdict';

interface Props {
  scores: Partial<Scores>;
  weights: Scores; // fractions
  tGo: number;
  tNo: number;
  legend?: boolean;
}

/** The score drawn as six weighted pieces laid end to end against the pass marks. */
export const BalanceLine: React.FC<Props> = ({ scores, weights, tGo, tNo, legend = true }) => {
  const [shown, setShown] = useState(false);
  const [focus, setFocus] = useState<DimensionKey | null>(null);

  useEffect(() => {
    const id = requestAnimationFrame(() => setShown(true));
    return () => cancelAnimationFrame(id);
  }, []);

  const pieces = DIMENSIONS.map((d) => ({ ...d, value: points(scores[d.key] ?? 0, weights[d.key]) }));
  const total = pieces.reduce((sum, p) => sum + p.value, 0);
  const marks = [
    { name: 'Pivot', at: tNo },
    { name: 'Go', at: tGo },
  ];

  return (
    <div>
      <div role="img" aria-label={`Score ${total.toFixed(1)} out of 100. Pivot from ${tNo}, go from ${tGo}.`} className="relative pb-1.5 pt-7">
        {marks.map((mark) => (
          <div key={mark.name} className="pointer-events-none absolute bottom-0 top-0 z-10" style={{ left: `${mark.at}%` }}>
            <span className="absolute top-0 -translate-x-1/2 whitespace-nowrap text-xs font-bold text-ink">
              {mark.name} {mark.at}
            </span>
            <span className="absolute bottom-0 top-5 w-[3px] -translate-x-1/2 rounded-full bg-ink" />
          </div>
        ))}

        <div className="flex h-14 overflow-hidden rounded-lg bg-mist">
          {pieces.map((p) => (
            <div
              key={p.key}
              onMouseEnter={() => setFocus(p.key)}
              onMouseLeave={() => setFocus(null)}
              title={`${p.label}: ${p.value.toFixed(1)} points`}
              className="h-full shrink-0 border-r-2 border-white transition-[width,opacity] duration-300 ease-out"
              style={{ width: shown ? `${p.value}%` : 0, background: p.color, opacity: focus && focus !== p.key ? 0.3 : 1 }}
            />
          ))}
        </div>
      </div>

      {legend && (
        <ul className="mt-4 grid grid-cols-1 gap-x-6 gap-y-1.5 text-sm sm:grid-cols-2 lg:grid-cols-3">
          {pieces.map((p) => (
            <li key={p.key} onMouseEnter={() => setFocus(p.key)} onMouseLeave={() => setFocus(null)} className="flex items-center gap-2">
              <span className="h-2.5 w-2.5 shrink-0 rounded-sm" style={{ background: p.color }} />
              <span className="text-muted">{p.label}</span>
              <span className="ml-auto font-semibold tabular-nums">{p.value.toFixed(1)}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
};
