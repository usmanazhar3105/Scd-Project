import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { clsx } from 'clsx';
import { useAuth } from '../context/AuthContext';
import { api } from '../services/api';
import { ComputeType, GoalType, Idea } from '../types';
import { BalanceLine } from '../components/BalanceLine';
import { PresetSwitch } from '../components/PresetSwitch';
import { PageHeader, Panel } from '../components/Panel';
import { DIMENSIONS, Evaluation, PRESETS, Scores, VERDICTS, evaluate } from '../domain/verdict';
import { SAMPLE_SCORES } from '../domain/sample';

const COMPUTE_LABEL: Record<ComputeType, string> = {
  laptop: 'Laptop only',
  free_gpu: 'Free GPU',
  paid: 'Paid cloud GPU',
};

/** One sentence on what stands between these scores and a Go. */
const explain = (result: Evaluation, scores: Scores, goal: GoalType) => {
  const { tGo, floor } = PRESETS[goal];
  if (result.blockedBy) return `${result.blockedBy} The rules reject this whatever the other scores say.`;
  const gap = result.score - tGo;
  if (result.verdict === 'GO') {
    return gap < 0.05 ? 'Right on the Go line.' : `${gap.toFixed(1)} points above the Go line.`;
  }
  const low = DIMENSIONS.find((d) => scores[d.key] < floor);
  if (low && gap > -0.05) {
    return `The total is high enough, but ${low.label.toLowerCase()} is under ${floor}, which blocks a Go.`;
  }
  return `${(-gap).toFixed(1)} points short of Go.`;
};

export const DashboardPage: React.FC = () => {
  const { profile } = useAuth();
  const navigate = useNavigate();

  const [idea, setIdea] = useState('');
  const [scores, setScores] = useState<Scores>(SAMPLE_SCORES);
  const [goal, setGoal] = useState<GoalType>(profile?.goal || 'startup');
  const [ideas, setIdeas] = useState<Idea[] | null>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    if (profile?.goal) setGoal(profile.goal);
  }, [profile?.goal]);

  useEffect(() => {
    api
      .getIdeas()
      .then(setIdeas)
      .catch((err) => setError(err.message));
  }, []);

  const result = evaluate(scores, goal);
  const style = VERDICTS[result.verdict];
  const changed = DIMENSIONS.some((d) => scores[d.key] !== SAMPLE_SCORES[d.key]);
  const profileGoal = PRESETS[profile?.goal || 'startup'];

  const missing = profile
    ? [
        !profile.hours_per_week && 'weekly hours',
        !profile.weeks_available && 'weeks available',
        !profile.skills?.length && 'skills',
        !profile.interests?.length && 'interests',
      ].filter(Boolean)
    : [];

  const setup: Array<[string, React.ReactNode]> = [
    ['Goal', profileGoal.label],
    ['Score needed for Go', `${profileGoal.tGo} of 100`],
    ['Hours a week', profile?.hours_per_week || 'Not set'],
    ['Weeks available', profile?.weeks_available || 'Not set'],
    ['Team size', profile?.team_size || 1],
    ['Computing power', COMPUTE_LABEL[profile?.compute || 'laptop']],
  ];

  const start = (e: React.FormEvent) => {
    e.preventDefault();
    if (!idea.trim()) return;
    navigate('/validate', { state: { prefilledText: idea.trim(), autoStart: true } });
  };

  return (
    <div className="page space-y-6">
      <PageHeader
        title="Dashboard"
        description="Test a new idea, or explore how the verdict rules respond to different scores."
        actions={
          <Link to="/discover" className="btn-quiet">
            Find ideas
          </Link>
        }
      />

      <Panel title="Test a new idea" description="A sentence or two is enough to start. You can add detail on the next screen.">
        <form onSubmit={start} className="flex flex-col gap-2 sm:flex-row">
          <input
            required
            aria-label="Your idea"
            value={idea}
            onChange={(e) => setIdea(e.target.value)}
            placeholder="For example: a tool that reminds students about assignment deadlines"
            className="field h-10 flex-1"
          />
          <button type="submit" className="btn-primary h-10 px-5">
            Test idea
          </button>
        </form>
        {missing.length > 0 && (
          <p className="mt-3 text-sm text-muted">
            Your profile is missing {missing.join(', ')}, so feasibility is judged on defaults.{' '}
            <Link to="/profile" className="link">
              Complete profile
            </Link>
          </p>
        )}
      </Panel>

      <div className="grid gap-6 lg:grid-cols-3">
        <Panel
          className="lg:col-span-2"
          title="Verdict explorer"
          description="Example scores, not from your idea. Drag a score to see how the verdict changes."
          actions={<PresetSwitch value={goal} onChange={setGoal} label="Weigh the scores as" />}
        >
          <div className="flex flex-wrap items-baseline justify-between gap-3">
            <p className={clsx('font-display text-5xl font-extrabold tabular-nums tracking-tight', style.text)} aria-live="polite">
              {style.word} {!result.blockedBy && result.score.toFixed(1)}
            </p>
            {changed && (
              <button type="button" onClick={() => setScores(SAMPLE_SCORES)} className="link text-sm">
                Reset scores
              </button>
            )}
          </div>
          <p id="verdict-reason" className="mt-2 text-sm font-medium">
            {explain(result, scores, goal)}
          </p>

          <div className={clsx('mt-6 transition-opacity', result.blockedBy && 'opacity-30')}>
            <BalanceLine scores={scores} goal={goal} legend={false} />
          </div>

          <ul className="mt-8 grid gap-x-10 gap-y-5 sm:grid-cols-2">
            {DIMENSIONS.map((d) => (
              <li key={d.key}>
                <label className="block">
                  <span className="flex items-center justify-between text-sm">
                    <span className="flex items-center gap-2 font-semibold">
                      <i className="h-2.5 w-2.5 rounded-sm" style={{ background: d.color }} />
                      {d.label}
                    </span>
                    <span className="tabular-nums text-muted">{scores[d.key].toFixed(1)} of 5</span>
                  </span>
                  <input
                    type="range"
                    min={0}
                    max={5}
                    step={0.1}
                    value={scores[d.key]}
                    onChange={(e) => setScores({ ...scores, [d.key]: Number(e.target.value) })}
                    aria-label={d.label}
                    className="slider mt-3"
                    style={{ '--fill': d.color, '--at': `${scores[d.key] * 20}%` } as React.CSSProperties}
                  />
                </label>
              </li>
            ))}
          </ul>
        </Panel>

        <div className="space-y-6">
          <Panel
            title="Your setup"
            actions={
              <Link to="/profile" className="link text-sm">
                Edit
              </Link>
            }
            bodyClassName="p-0"
          >
            <dl className="divide-y divide-line">
              {setup.map(([term, value]) => (
                <div key={term} className="flex justify-between gap-4 px-5 py-3 text-sm">
                  <dt className="text-muted">{term}</dt>
                  <dd className="font-semibold tabular-nums">{value}</dd>
                </div>
              ))}
            </dl>
          </Panel>

          <Panel title="Recent ideas" bodyClassName={ideas?.length ? 'p-0' : undefined}>
            {error ? (
              <p role="alert" className="notice-error">
                Could not load your ideas: {error}
              </p>
            ) : ideas === null ? (
              <p className="text-sm text-muted">Loading your ideas</p>
            ) : ideas.length === 0 ? (
              <p className="text-sm leading-relaxed text-muted">
                No saved ideas yet. Results are not saved until the agents are connected.
              </p>
            ) : (
              <ul className="divide-y divide-line">
                {ideas.slice(0, 4).map((item) => (
                  <li key={item.id}>
                    <Link to="/history" className="block truncate px-5 py-3 text-sm font-semibold hover:bg-mist">
                      {item.title}
                    </Link>
                  </li>
                ))}
              </ul>
            )}
          </Panel>
        </div>
      </div>
    </div>
  );
};
