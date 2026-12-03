import React, { useEffect, useState } from 'react';
import { DIMENSIONS, DimensionKey, PRESETS, Scores, points, weightedTotal } from '../domain/verdict';
import { GoalType } from '../types';

interface Props {
  scores: Scores;
  goal: GoalType;
  legend?: boolean;
}

/** The score drawn as six weighted pieces laid end to end against the pass marks. */
export const BalanceLine: React.FC<Props> = ({ scores, goal, legend = true }) => {
  const preset = PRESETS[goal];
  const [shown, setShown] = useState(false);
  const [focus, setFocus] = useState<DimensionKey | null>(null);

  useEffect(() => {
    const id = requestAnimationFrame(() => setShown(true));
    return () => cancelAnimationFrame(id);
  }, []);

  const total = weightedTotal(scores, preset.weights);
  const marks = [
    { name: 'Pivot', at: preset.tNo },
    { name: 'Go', at: preset.tGo },
  ];

  return (
    <div>
      <div
        role="img"
        aria-label={`Score ${total.toFixed(1)} out of 100. Pivot from ${preset.tNo}, go from ${preset.tGo}.`}
        className="relative pb-1.5 pt-7"
      >
        {marks.map((mark) => (
          <div
            key={mark.name}
            className="pointer-events-none absolute bottom-0 top-0 z-10 transition-[left] duration-300 ease-out"
            style={{ left: `${mark.at}%` }}
          >
            <span className="absolute top-0 -translate-x-1/2 whitespace-nowrap text-xs font-bold text-ink">
              {mark.name} {mark.at}
            </span>
            <span className="absolute bottom-0 top-5 w-[3px] -translate-x-1/2 rounded-full bg-ink" />
          </div>
        ))}

        <div className="flex h-14 overflow-hidden rounded-lg bg-mist">
          {DIMENSIONS.map((d) => {
            const value = points(scores[d.key], preset.weights[d.key]);
            return (
              <div
                key={d.key}
                onMouseEnter={() => setFocus(d.key)}
                onMouseLeave={() => setFocus(null)}
                title={`${d.label}: ${value.toFixed(1)} points`}
                className="h-full shrink-0 border-r-2 border-white transition-[width,opacity] duration-300 ease-out"
                style={{
                  width: shown ? `${value}%` : 0,
                  background: d.color,
                  opacity: focus && focus !== d.key ? 0.3 : 1,
                }}
              />
            );
          })}
        </div>
      </div>

      {legend && (
      <ul className="mt-4 grid grid-cols-1 gap-x-6 gap-y-1.5 text-sm sm:grid-cols-2 lg:grid-cols-3">
        {DIMENSIONS.map((d) => (
          <li key={d.key} onMouseEnter={() => setFocus(d.key)} onMouseLeave={() => setFocus(null)} className="flex items-center gap-2">
            <span className="h-2.5 w-2.5 shrink-0 rounded-sm" style={{ background: d.color }} />
            <span className="text-muted">{d.label}</span>
            <span className="ml-auto font-semibold tabular-nums">{points(scores[d.key], preset.weights[d.key]).toFixed(1)}</span>
          </li>
        ))}
      </ul>
      )}
    </div>
  );
};
