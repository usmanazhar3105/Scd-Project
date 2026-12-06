// @vitest-environment jsdom
import React from 'react';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { RunView } from './components/RunView';
import { VerdictCard } from './components/VerdictCard';
import { GOALS, PRESETS } from './domain/verdict';
import { api } from './services/api';
import { Run, Verdict } from './types';

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

const card: Verdict = {
  verdict: 'PIVOT',
  stability: 'BORDERLINE',
  score: 62.5,
  confidence: 0.7,
  gates: { evidence: 'pass', feasibility: 'fail' },
  weights: { demand_pain: 25 },
  thresholds: { T_go: 70, T_no: 50, floor: 1.5 },
  scores: [{ dimension: 'demand_pain', score: 3, confidence: 0.6, evidence_ids: ['c1#c0'], reason: 'Many complaints.' }],
  what_would_make_go: [{ change: 'Raise demand.', new_score: 71 }],
  missing: [],
  reason: 'Score is below 70.',
  evidence: [{ evidence_id: 'c1#c0', title: 'Forum post', quote: 'It hurts every week.', source: 'hackernews', url: 'https://example.org/1' }],
};

const run = (extra: Partial<Run>): Run => ({ run_id: 'r1', kind: 'validate', idea_id: 'i1', status: 'completed', ...extra });

const show = (state: Run) => {
  vi.spyOn(api, 'getRun').mockResolvedValue(state);
  vi.spyOn(api, 'streamEvents').mockResolvedValue();
  render(
    <MemoryRouter>
      <RunView runId="r1" onOpen={() => {}} />
    </MemoryRouter>,
  );
};

describe('verdict card', () => {
  it('shows the verdict, gates, evidence link and what would make it a go', () => {
    render(<VerdictCard card={card} ideaId="i1" />);
    expect(screen.getByRole('heading', { name: 'Pivot' })).toBeTruthy();
    expect(screen.getByText(/Borderline/)).toBeTruthy();
    expect(screen.getByText('Failed')).toBeTruthy();
    expect(screen.getByText('Forum post').getAttribute('href')).toBe('https://example.org/1');
    expect(screen.getByText(/Raise demand/)).toBeTruthy();
  });

  it('challenges a claim through the API and reloads when it is upheld', async () => {
    const challenge = vi
      .spyOn(api, 'challenge')
      .mockResolvedValue({ outcome: { upheld: true, objection: 'Only one source.', version: 2 } });
    const reload = vi.fn();
    render(<VerdictCard card={card} ideaId="i1" onChanged={reload} />);
    fireEvent.click(screen.getByRole('button', { name: 'Challenge this claim' }));
    await waitFor(() => expect(reload).toHaveBeenCalled());
    expect(challenge).toHaveBeenCalledWith('i1', 'demand_pain');
    expect(screen.getByRole('status').textContent).toContain('Only one source.');
  });

  it('has no actions when it is read only', () => {
    render(<VerdictCard card={card} />);
    expect(screen.queryByRole('button', { name: 'Challenge this claim' })).toBeNull();
    expect(screen.queryByText('What if')).toBeNull();
  });
});

describe('run view', () => {
  it('asks for approval with the cost and sends the decision', async () => {
    const approve = vi.spyOn(api, 'approve').mockResolvedValue({});
    show(run({ status: 'waiting_approval', approval: { estimated_cost_usd: 0.15, spent_usd: 0.02, reason: 'Search again.' } }));
    expect(await screen.findByText(/Estimated cost \$0.15/)).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: 'Decline' }));
    await waitFor(() => expect(approve).toHaveBeenCalledWith('r1', false));
  });

  it('asks the clarifying question and sends the answer', async () => {
    const answer = vi.spyOn(api, 'submitAnswer').mockResolvedValue({});
    show(run({ status: 'waiting_clarification', question: 'Who is the user?' }));
    expect(await screen.findByText('Who is the user?')).toBeTruthy();
    fireEvent.change(screen.getByLabelText('Your answer'), { target: { value: 'Lab teams' } });
    fireEvent.click(screen.getByText('Send answer'));
    await waitFor(() => expect(answer).toHaveBeenCalledWith('r1', 'Lab teams', 'Who is the user?'));
  });

  it('shows why a run failed and gives no verdict', async () => {
    show(run({ status: 'failed', error: 'Step score failed: validators unreachable' }));
    expect(await screen.findByText(/validators unreachable/)).toBeTruthy();
    expect(screen.queryByText('out of 100')).toBeNull();
  });
});

describe('presets shown to the user', () => {
  it('match config/weights.json', () => {
    const config = JSON.parse(readFileSync(resolve(__dirname, '../../../config/weights.json'), 'utf-8'));
    for (const goal of GOALS) {
      const { weights, thresholds } = config.presets[goal];
      for (const [dimension, percent] of Object.entries(weights)) {
        expect(PRESETS[goal].weights[dimension as keyof (typeof PRESETS)[typeof goal]['weights']] * 100).toBeCloseTo(percent as number);
      }
      expect([PRESETS[goal].tGo, PRESETS[goal].tNo, PRESETS[goal].floor]).toEqual([thresholds.T_go, thresholds.T_no, thresholds.floor]);
    }
  });
});
