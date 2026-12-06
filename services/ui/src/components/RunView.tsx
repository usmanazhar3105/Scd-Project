import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { clsx } from 'clsx';
import { useRun } from '../hooks/useRun';
import { api } from '../services/api';
import { VERDICTS } from '../domain/verdict';
import { ClarifyingQuestionModal } from './ClarifyingQuestionModal';
import { LiveProgressPanel } from './LiveProgressPanel';
import { Panel } from './Panel';
import { VerdictCard } from './VerdictCard';

interface Props {
  runId: string;
  onOpen: (runId: string) => void;
}

/** Everything that belongs to one run: progress, question, approval, result. */
export const RunView: React.FC<Props> = ({ runId, onOpen }) => {
  const { run, events, error, refresh } = useRun(runId);
  const [questionClosed, setQuestionClosed] = useState(false);
  const [actionError, setActionError] = useState('');

  if (!run) {
    return error ? (
      <p role="alert" className="notice-error">
        {error}
      </p>
    ) : (
      <p className="text-sm text-muted" role="status">
        Loading the run
      </p>
    );
  }

  const decide = async (approved: boolean) => {
    setActionError('');
    try {
      await api.approve(runId, approved);
      refresh();
    } catch (err) {
      setActionError((err as Error).message);
    }
  };

  // The stored card has evidence. A fresh run keeps it next to the verdict.
  const card = run.verdict && {
    ...run.verdict,
    evidence: run.evidence ?? run.verdict.evidence,
    claim_checks: run.claim_checks ?? run.verdict.claim_checks,
    objections: run.objections ?? run.verdict.objections,
  };

  return (
    <div className="space-y-6">
      <LiveProgressPanel events={events} status={run.status} cost={run.current_cost_usd ?? 0} />

      {(error || actionError) && (
        <p role="alert" className="notice-error">
          {actionError || error}
        </p>
      )}
      {run.status === 'failed' && (
        <p role="alert" className="notice-error">
          {run.error}
        </p>
      )}

      {run.status === 'waiting_clarification' && run.question && !questionClosed && (
        <ClarifyingQuestionModal
          question={run.question}
          onSubmit={async (answer) => {
            await api.submitAnswer(runId, answer, run.question ?? undefined);
            setQuestionClosed(true);
            refresh();
          }}
          onClose={() => setQuestionClosed(true)}
        />
      )}
      {run.status === 'waiting_clarification' && questionClosed && (
        <button type="button" className="btn-quiet" onClick={() => setQuestionClosed(false)}>
          Answer the question
        </button>
      )}

      {run.status === 'waiting_approval' && run.approval && (
        <Panel title="Approve a deeper search?">
          <p className="text-sm">{run.approval.reason}</p>
          <p className="mt-2 text-sm font-semibold">
            Estimated cost ${run.approval.estimated_cost_usd.toFixed(2)}. Spent so far ${run.approval.spent_usd.toFixed(4)}.
          </p>
          <div className="mt-4 flex gap-2">
            <button type="button" className="btn-primary" onClick={() => decide(true)}>
              Approve
            </button>
            <button type="button" className="btn-quiet" onClick={() => decide(false)}>
              Decline
            </button>
          </div>
        </Panel>
      )}

      {run.kind === 'validate' && run.status === 'completed' && card && (
        <VerdictCard card={card} ideaId={run.idea_id} onChanged={refresh} onApplied={onOpen} />
      )}

      {run.kind === 'discover' && run.status === 'completed' && (
        <Panel title={`${run.ranked_ideas?.length ?? 0} ideas, best first`} bodyClassName="p-0">
          <ul className="divide-y divide-line">
            {run.ranked_ideas?.map((item) => (
              <li key={item.run_id} className="grid gap-3 p-5 md:grid-cols-[9rem_1fr_auto] md:items-center">
                <p className={clsx('font-display text-xl font-extrabold', VERDICTS[item.verdict].text)}>
                  {VERDICTS[item.verdict].word}
                  {item.verdict !== 'INSUFFICIENT_EVIDENCE' && (
                    <span className="block text-sm tabular-nums">{item.score.toFixed(1)} of 100</span>
                  )}
                </p>
                <div>
                  <h3 className="font-semibold">{item.idea.title}</h3>
                  <p className="mt-1 text-sm leading-relaxed">{item.idea.description}</p>
                  <p className="mt-1 text-sm text-muted">{item.reason}</p>
                </div>
                <Link to={`/validate?run=${item.run_id}`} className="btn-quiet">
                  Open verdict
                </Link>
              </li>
            ))}
          </ul>
        </Panel>
      )}
    </div>
  );
};
