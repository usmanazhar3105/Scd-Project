import React, { useState } from 'react';
import { clsx } from 'clsx';
import { api } from '../services/api';
import { DIMENSIONS, Scores, VERDICTS, labelOf } from '../domain/verdict';
import { Verdict } from '../types';
import { BalanceLine } from './BalanceLine';

interface Props {
  card: Verdict;
  /** Without an idea id the card is read only. */
  ideaId?: string | null;
  onChanged?: () => void;
  onApplied?: (runId: string) => void;
}

const GATE_NAMES: Record<string, string> = {
  evidence: 'Evidence (3 sources, 2 platforms)',
  feasibility: 'Effort fits your hours',
  risk: 'No legal or safety blocker',
  duplicate: 'Not a copy of a product',
};
const GATE_RESULT: Record<string, string> = { pass: 'Passed', fail: 'Failed', not_checked: 'Not checked' };

const EvidenceList: React.FC<{ card: Verdict; ids: string[] }> = ({ card, ids }) => (
  <ul className="mt-2 space-y-2">
    {ids.map((id) => {
      const item = card.evidence?.find((e) => e.evidence_id === id);
      return (
        <li key={id} className="rounded-lg bg-mist p-3 text-sm leading-relaxed">
          {item ? (
            <>
              <blockquote>“{item.quote}”</blockquote>
              <p className="mt-1 text-muted">
                {item.url ? (
                  <a className="link" href={item.url} target="_blank" rel="noreferrer noopener">
                    {item.title || item.url}
                  </a>
                ) : (
                  item.title
                )}{' '}
                ({item.source}, <code>{id}</code>)
              </p>
            </>
          ) : (
            <code>{id}</code>
          )}
        </li>
      );
    })}
  </ul>
);

const WhatIf: React.FC<{ card: Verdict; ideaId: string; onApplied?: (runId: string) => void }> = ({
  card,
  ideaId,
  onApplied,
}) => {
  const [changes, setChanges] = useState<Record<string, number>>({});
  const [preview, setPreview] = useState<Verdict | null>(null);
  const [revision, setRevision] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  const run = async (work: () => Promise<void>) => {
    setBusy(true);
    setError('');
    try {
      await work();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="space-y-5 border-t border-line pt-6">
      <div>
        <h3 className="font-semibold">What if</h3>
        <p className="text-sm text-muted">Move a score to see what the rules would say. This changes nothing.</p>
        <ul className="mt-3 grid gap-x-8 gap-y-3 sm:grid-cols-2">
          {card.scores
            .filter((s) => s.score !== null)
            .map((s) => {
              const value = changes[s.dimension] ?? (s.score as number);
              return (
                <li key={s.dimension}>
                  <label className="block text-sm">
                    <span className="flex justify-between">
                      <span className="font-semibold">{labelOf(s.dimension)}</span>
                      <span className="tabular-nums text-muted">{value} of 5</span>
                    </span>
                    <input
                      type="range"
                      min={0}
                      max={5}
                      step={0.5}
                      value={value}
                      onChange={(e) => setChanges({ ...changes, [s.dimension]: Number(e.target.value) })}
                      className="w-full accent-brand"
                    />
                  </label>
                </li>
              );
            })}
        </ul>
        <button
          type="button"
          className="btn-quiet mt-3"
          disabled={busy || Object.keys(changes).length === 0}
          onClick={() => run(async () => setPreview((await api.previewWhatIf(ideaId, changes)).preview))}
        >
          Preview
        </button>
        {preview && (
          <p className="mt-3 text-sm font-semibold" aria-live="polite">
            With these scores: {VERDICTS[preview.verdict].word}, {preview.score.toFixed(1)} of 100.
          </p>
        )}
      </div>

      <div>
        <label className="block">
          <span className="label">Apply a change to the idea (creates a new version)</span>
          <textarea
            rows={3}
            value={revision}
            onChange={(e) => setRevision(e.target.value)}
            placeholder="For example: sell only to university lab teams"
            className="field"
          />
        </label>
        <button
          type="button"
          className="btn-primary mt-2"
          disabled={busy || !revision.trim()}
          onClick={() => run(async () => onApplied?.((await api.applyRevision(ideaId, revision.trim())).run_id))}
        >
          Score the new version
        </button>
      </div>
      {error && (
        <p role="alert" className="notice-error">
          {error}
        </p>
      )}
    </section>
  );
};

export const VerdictCard: React.FC<Props> = ({ card, ideaId, onChanged, onApplied }) => {
  const style = VERDICTS[card.verdict];
  const [message, setMessage] = useState('');
  const [challenging, setChallenging] = useState('');
  const scores = Object.fromEntries(card.scores.map((s) => [s.dimension, s.score ?? 0])) as Scores;
  const weights = Object.fromEntries(DIMENSIONS.map((d) => [d.key, (card.weights[d.key] ?? 0) / 100])) as Scores;
  const judged = card.verdict !== 'INSUFFICIENT_EVIDENCE';

  const challenge = async (dimension: string) => {
    setChallenging(dimension);
    setMessage('');
    try {
      const { outcome } = await api.challenge(ideaId as string, dimension);
      setMessage(
        outcome.upheld
          ? `Objection accepted, now version ${outcome.version}: ${outcome.objection}`
          : `The claim holds. ${outcome.objection}`,
      );
      if (outcome.upheld) onChanged?.();
    } catch (err) {
      setMessage((err as Error).message);
    } finally {
      setChallenging('');
    }
  };

  return (
    <article className="sheet overflow-hidden">
      <header className={clsx('flex flex-wrap items-end justify-between gap-6 p-6 sm:p-8', style.soft)}>
        <div aria-live="polite">
          <h2 className={clsx('font-display text-5xl font-extrabold leading-none tracking-tight sm:text-6xl', style.text)}>
            {style.word}
          </h2>
          <p className="mt-3 max-w-md text-base font-medium">{style.meaning}</p>
          <p className="mt-1 max-w-md text-sm">{card.reason}</p>
        </div>
        {judged && (
          <div className="sm:text-right">
            <p className="font-display text-5xl font-extrabold leading-none tabular-nums">{card.score.toFixed(1)}</p>
            <p className="mt-1 text-sm text-muted">out of 100</p>
            <p className="mt-2 text-sm font-semibold">
              Confidence {Math.round(card.confidence * 100)}%.{' '}
              {card.stability === 'BORDERLINE' ? 'Borderline: a small change flips it.' : 'Stable under small changes.'}
            </p>
          </div>
        )}
      </header>

      <div className="space-y-8 p-6 sm:p-8">
        {card.missing.length > 0 && (
          <section>
            <h3 className="mb-2 font-semibold">What is missing</h3>
            <ul className="list-disc space-y-1 pl-5 text-sm">
              {card.missing.map((m) => (
                <li key={m}>{m}</li>
              ))}
            </ul>
          </section>
        )}

        <section>
          <h3 className="mb-2 font-semibold">Hard gates</h3>
          <ul className="grid gap-2 text-sm sm:grid-cols-2">
            {Object.entries(card.gates).map(([gate, result]) => (
              <li key={gate} className={clsx('rounded-lg px-3 py-2', result === 'fail' ? 'bg-nogo-soft text-nogo' : 'bg-mist')}>
                <strong>{GATE_RESULT[result] ?? result}</strong>: {GATE_NAMES[gate] ?? gate}
              </li>
            ))}
          </ul>
        </section>

        {judged && (
          <BalanceLine scores={scores} weights={weights} tGo={card.thresholds.T_go} tNo={card.thresholds.T_no} />
        )}

        <section>
          <h3 className="mb-3 font-semibold">Six scores, each out of 5</h3>
          <ul className="divide-y divide-line border-y border-line">
            {card.scores.map((s) => {
              const check = card.claim_checks?.find((c) => c.dimension === s.dimension);
              return (
                <li key={s.dimension} className="py-4">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <p className="font-semibold">
                      {labelOf(s.dimension)}
                      <span className="ml-2 text-xs font-normal text-muted">{card.weights[s.dimension]}% weight</span>
                    </p>
                    <p className="text-right tabular-nums">
                      <span className="text-lg font-bold">{s.score === null ? 'No score' : s.score}</span>
                      <span className="ml-2 text-xs text-muted">confidence {Math.round(s.confidence * 100)}%</span>
                    </p>
                  </div>
                  <p className="mt-1 text-sm leading-relaxed">{s.reason}</p>
                  {check?.supported === false && (
                    <p className="mt-1 text-sm font-semibold text-nogo">The critic found this claim unsupported: {check.reason}</p>
                  )}
                  {s.model && <p className="mt-1 text-xs text-muted">Scored by {s.model}</p>}
                  <div className="mt-2 flex flex-wrap items-center gap-3">
                    {s.evidence_ids.length > 0 && (
                      <details className="w-full">
                        <summary className="link cursor-pointer text-sm">Evidence ({s.evidence_ids.length})</summary>
                        <EvidenceList card={card} ids={s.evidence_ids} />
                      </details>
                    )}
                    {ideaId && s.score !== null && (
                      <button type="button" className="btn-quiet" disabled={!!challenging} onClick={() => challenge(s.dimension)}>
                        {challenging === s.dimension ? 'Challenging' : 'Challenge this claim'}
                      </button>
                    )}
                  </div>
                </li>
              );
            })}
          </ul>
          {message && (
            <p role="status" className="mt-3 rounded-lg bg-mist px-4 py-3 text-sm">
              {message}
            </p>
          )}
        </section>

        {!!card.objections?.length && (
          <section>
            <h3 className="mb-2 font-semibold">Accepted objections</h3>
            <ul className="space-y-2 text-sm">
              {card.objections.map((o, i) => (
                <li key={i} className="rounded-lg bg-nogo-soft px-4 py-3">
                  <strong>{labelOf(o.dimension)}:</strong> {o.text}
                </li>
              ))}
            </ul>
          </section>
        )}

        {card.what_would_make_go.length > 0 && (
          <section>
            <h3 className="mb-2 font-semibold">What would make it a go</h3>
            <ul className="space-y-2 text-sm">
              {card.what_would_make_go.map((s) => (
                <li key={s.change} className="rounded-lg bg-go-soft px-4 py-3">
                  {s.change}
                  {s.new_score ? ` The total becomes ${s.new_score}.` : ''}
                </li>
              ))}
            </ul>
          </section>
        )}

        {card.sensitivity && card.sensitivity.flips.length > 0 && (
          <section>
            <h3 className="mb-2 font-semibold">
              Sensitivity: {card.sensitivity.flipped} of {card.sensitivity.runs} small changes flip the verdict
            </h3>
            <ul className="list-disc pl-5 text-sm">
              {card.sensitivity.flips.map((f) => (
                <li key={f}>{f}</li>
              ))}
            </ul>
          </section>
        )}

        {ideaId && judged && <WhatIf card={card} ideaId={ideaId} onApplied={onApplied} />}
      </div>
    </article>
  );
};
