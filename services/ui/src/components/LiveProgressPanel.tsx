import React from 'react';
import { clsx } from 'clsx';
import { Check, Loader2, PauseCircle } from 'lucide-react';
import { SAMPLE_STEPS } from '../domain/sample';

interface Props {
  completed: number;
  status: 'running' | 'waiting' | 'done';
  cost: number;
  elapsed: number;
}

export const LiveProgressPanel: React.FC<Props> = ({ completed, status, cost, elapsed }) => (
  <section className="sheet p-5" aria-label="Run progress">
    <div className="mb-5 flex flex-wrap items-baseline justify-between gap-3">
      <h2 className="font-semibold" aria-live="polite">
        {status === 'done'
          ? 'Run finished'
          : status === 'waiting'
            ? 'Paused for your answer'
            : `${SAMPLE_STEPS[completed]?.agent ?? 'Verdict'} is working`}
      </h2>
      <p className="text-sm tabular-nums text-muted">
        {elapsed.toFixed(1)} s elapsed, simulated cost ${cost.toFixed(4)}
      </p>
    </div>

    <ol className="grid gap-3 sm:grid-cols-3 lg:grid-cols-6">
      {SAMPLE_STEPS.map((step, i) => {
        const done = i < completed;
        const active = i === completed && status !== 'done';
        return (
          <li
            key={step.agent}
            className={clsx('border-t-4 pt-3 transition-colors', done ? 'border-brand' : active ? 'border-pivot-bright' : 'border-line')}
          >
            <p className={clsx('flex items-center gap-1.5 font-semibold', !done && !active && 'text-muted')}>
              {done && <Check className="h-4 w-4 text-brand" aria-label="Done" />}
              {active && status === 'running' && <Loader2 className="h-4 w-4 animate-spin" aria-label="Working" />}
              {active && status === 'waiting' && <PauseCircle className="h-4 w-4" aria-label="Waiting" />}
              {step.agent}
            </p>
            <p className="mt-0.5 text-sm text-muted">{step.does}</p>
          </li>
        );
      })}
    </ol>
  </section>
);
