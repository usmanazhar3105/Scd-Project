import React from 'react';
import { RunEvent, RunStatus } from '../types';

interface Props {
  events: RunEvent[];
  status: RunStatus;
  cost: number;
}

const HEADINGS: Record<RunStatus, string> = {
  queued: 'Waiting to start',
  running: 'The agents are working',
  waiting_clarification: 'Paused for your answer',
  waiting_approval: 'Paused for your approval',
  completed: 'Run finished',
  failed: 'Run failed',
};

const describe = (event: RunEvent) => {
  const data = event.data ?? {};
  const who = [data.agent, data.tool].filter(Boolean).join(': ');
  const name = event.type.replace(/_/g, ' ');
  return who ? `${name} (${who})` : name;
};

export const LiveProgressPanel: React.FC<Props> = ({ events, status, cost }) => (
  <section className="sheet p-5" aria-label="Run progress">
    <div className="mb-3 flex flex-wrap items-baseline justify-between gap-3">
      <h2 className="font-semibold" aria-live="polite">
        {HEADINGS[status]}
      </h2>
      <p className="text-sm tabular-nums text-muted">Spent ${cost.toFixed(4)}</p>
    </div>
    <ol className="max-h-56 space-y-1 overflow-y-auto text-sm text-muted">
      {events
        .filter((e) => e.type !== 'current_state')
        .map((event, i) => (
          <li key={i}>{describe(event)}</li>
        ))}
    </ol>
  </section>
);
