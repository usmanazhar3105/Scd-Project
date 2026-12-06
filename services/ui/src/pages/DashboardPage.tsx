import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { clsx } from 'clsx';
import { useAuth } from '../context/AuthContext';
import { api } from '../services/api';
import { ComputeType, Idea } from '../types';
import { PageHeader, Panel } from '../components/Panel';
import { PRESETS, VERDICTS } from '../domain/verdict';

const COMPUTE_LABEL: Record<ComputeType, string> = {
  laptop: 'Laptop only',
  free_gpu: 'Free GPU',
  paid: 'Paid cloud GPU',
};

export const DashboardPage: React.FC = () => {
  const { profile } = useAuth();
  const navigate = useNavigate();
  const [idea, setIdea] = useState('');
  const [ideas, setIdeas] = useState<Idea[] | null>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    api
      .getIdeas()
      .then(setIdeas)
      .catch((err) => setError(err.message));
  }, []);

  const preset = PRESETS[profile?.goal || 'startup'];
  const incomplete = profile && (!profile.hours_per_week || !profile.weeks_available);

  const setup: Array<[string, React.ReactNode]> = [
    ['Goal', preset.label],
    ['Score needed for Go', `${preset.tGo} of 100`],
    ['Hours a week', profile?.hours_per_week || 'Not set'],
    ['Weeks available', profile?.weeks_available || 'Not set'],
    ['Team size', profile?.team_size || 1],
    ['Computing power', COMPUTE_LABEL[profile?.compute || 'laptop']],
  ];

  const start = (e: React.FormEvent) => {
    e.preventDefault();
    if (idea.trim()) navigate('/validate', { state: { prefilledText: idea.trim() } });
  };

  return (
    <div className="page space-y-6">
      <PageHeader
        title="Dashboard"
        description="Test a new idea, or look at your earlier verdicts."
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
        {incomplete && (
          <p className="mt-3 text-sm text-muted">
            Set your hours and weeks before you validate.{' '}
            <Link to="/profile" className="link">
              Complete profile
            </Link>
          </p>
        )}
      </Panel>

      <div className="grid gap-6 lg:grid-cols-3">
        <Panel className="lg:col-span-2" title="Recent verdicts" bodyClassName={ideas?.length ? 'p-0' : undefined}>
          {error ? (
            <p role="alert" className="notice-error">
              Could not load your ideas: {error}
            </p>
          ) : ideas === null ? (
            <p className="text-sm text-muted">Loading your ideas</p>
          ) : ideas.length === 0 ? (
            <p className="text-sm text-muted">No saved ideas yet.</p>
          ) : (
            <ul className="divide-y divide-line">
              {ideas.slice(0, 6).map((item) => (
                <li key={item.id}>
                  <Link to="/history" className="flex justify-between gap-4 px-5 py-3 text-sm hover:bg-mist">
                    <span className="truncate font-semibold">{item.title}</span>
                    <span className={clsx('font-semibold', item.latest && VERDICTS[item.latest.verdict].text)}>
                      {item.latest ? VERDICTS[item.latest.verdict].word : 'No verdict'}
                    </span>
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </Panel>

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
      </div>
    </div>
  );
};
