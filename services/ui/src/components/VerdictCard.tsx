import React from 'react';
import { clsx } from 'clsx';
import { ChevronDown } from 'lucide-react';
import { DIMENSIONS, PRESETS, Scores, VERDICTS, evaluate } from '../domain/verdict';
import { SAMPLE_EVIDENCE, SAMPLE_RISKS } from '../domain/sample';
import { GoalType } from '../types';
import { BalanceLine } from './BalanceLine';
import { PresetSwitch } from './PresetSwitch';

interface Props {
  scores: Scores;
  goal: GoalType;
  onGoalChange: (goal: GoalType) => void;
}

export const VerdictCard: React.FC<Props> = ({ scores, goal, onGoalChange }) => {
  const result = evaluate(scores, goal);
  const preset = PRESETS[goal];
  const style = VERDICTS[result.verdict];
  const labelOf = (key: string) => DIMENSIONS.find((d) => d.key === key)!.label;

  return (
    <article className="sheet overflow-hidden">
      <header className={clsx('flex flex-wrap items-end justify-between gap-6 p-6 sm:p-8', style.soft)}>
        <div aria-live="polite">
          <h2 className={clsx('font-display text-6xl font-extrabold leading-none tracking-tight sm:text-7xl', style.text)}>
            {style.word}
          </h2>
          <p className="mt-3 max-w-md text-base font-medium">{style.meaning}</p>
        </div>
        <div className="sm:text-right">
          <p className="font-display text-5xl font-extrabold leading-none tabular-nums">{result.score.toFixed(1)}</p>
          <p className="mt-1 text-sm text-muted">out of 100</p>
          <p className="mt-2 text-sm font-semibold">
            {result.borderline ? 'Borderline: a small change flips it' : 'Stable under small changes'}
          </p>
        </div>
      </header>

      <div className="space-y-10 p-6 sm:p-8">
        <section>
          <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
            <div>
              <h3 className="font-semibold">Where the score comes from</h3>
              <p className="text-sm text-muted">Switch goals to weigh the same scores differently. {preset.summary}</p>
            </div>
            <PresetSwitch value={goal} onChange={onGoalChange} label="Weigh the result as" />
          </div>
          <BalanceLine scores={scores} goal={goal} />
        </section>

        <section>
          <h3 className="mb-1 font-semibold">Six scores, each out of 5</h3>
          <p className="mb-4 text-sm text-muted">
            The red tick marks {preset.floor}. Any score below it blocks a go, whatever the total.
          </p>
          <ul className="divide-y divide-line border-y border-line">
            {DIMENSIONS.map((d) => (
              <li key={d.key} className="grid grid-cols-[1fr_auto] items-center gap-x-5 gap-y-2 py-3.5 sm:grid-cols-[17rem_1fr_6rem]">
                <div>
                  <p className="font-semibold">{d.label}</p>
                  <p className="text-sm text-muted">{d.hint}</p>
                </div>
                <div className="relative order-last col-span-2 h-2.5 rounded-full bg-mist sm:order-none sm:col-span-1">
                  <div
                    className="h-full rounded-full bg-brand transition-[width] duration-300"
                    style={{ width: `${(scores[d.key] / 5) * 100}%` }}
                  />
                  <span className="absolute -top-1 h-[18px] w-0.5 bg-nogo" style={{ left: `${(preset.floor / 5) * 100}%` }} />
                </div>
                <p className="text-right tabular-nums">
                  <span className="text-lg font-bold">{scores[d.key].toFixed(1)}</span>
                  <span className="block text-xs text-muted">{Math.round(preset.weights[d.key] * 100)}% weight</span>
                </p>
              </li>
            ))}
          </ul>
        </section>

        <div className="grid gap-8 md:grid-cols-2">
          {result.verdict !== 'GO' && (
            <section>
              <h3 className="mb-3 font-semibold">What would make it a go</h3>
              {result.fixes.length ? (
                <ul className="space-y-2">
                  {result.fixes.map((f) => (
                    <li key={f.key} className="rounded-xl bg-go-soft px-4 py-3 text-sm">
                      Raise <strong>{labelOf(f.key).toLowerCase()}</strong> from {f.from.toFixed(1)} to {f.to.toFixed(1)} and
                      the total becomes <strong>{f.newScore.toFixed(1)}</strong>.
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-sm text-muted">No single one-point improvement is enough. Rethink the idea's shape.</p>
              )}
            </section>
          )}
          <section>
            <h3 className="mb-3 font-semibold">Main risks</h3>
            <ul className="space-y-3 text-sm leading-relaxed">
              {SAMPLE_RISKS.map((risk) => (
                <li key={risk} className="rounded-xl bg-nogo-soft px-4 py-3">
                  {risk}
                </li>
              ))}
            </ul>
          </section>
        </div>

        <details className="group border-t border-line pt-4">
          <summary className="flex cursor-pointer list-none items-center justify-between font-semibold">
            Evidence ({SAMPLE_EVIDENCE.length} sample quotes)
            <ChevronDown className="h-4 w-4 transition-transform group-open:rotate-180" />
          </summary>
          <div className="mt-4 grid gap-4 md:grid-cols-2">
            {SAMPLE_EVIDENCE.map((e) => (
              <figure key={e.title} className="rounded-xl bg-mist p-4">
                <blockquote className="leading-relaxed">“{e.excerpt}”</blockquote>
                <figcaption className="mt-2 text-sm text-muted">{e.title}, made up for this sample</figcaption>
              </figure>
            ))}
          </div>
        </details>
      </div>
    </article>
  );
};
