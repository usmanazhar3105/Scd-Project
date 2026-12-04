import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { clsx } from 'clsx';
import { ChevronDown } from 'lucide-react';
import { api } from '../services/api';
import { useAuth } from '../context/AuthContext';
import { GoalType, Idea, IdeaVersion } from '../types';
import { PresetSwitch } from '../components/PresetSwitch';
import { PageHeader, Panel } from '../components/Panel';
import { DIMENSIONS, VERDICTS, evaluate } from '../domain/verdict';
import { SAMPLE_PREVIOUS_SCORES, SAMPLE_SCORES } from '../domain/sample';

const Comparison: React.FC = () => {
  const { profile } = useAuth();
  const [goal, setGoal] = useState<GoalType>(profile?.goal || 'startup');
  const versions = [
    { name: 'First version', result: evaluate(SAMPLE_PREVIOUS_SCORES, goal) },
    { name: 'Second version', result: evaluate(SAMPLE_SCORES, goal) },
  ];
  const left = (score: number) => `${(score / 5) * 100}%`;

  return (
    <Panel
      title="Compare two versions"
      description="Example data, not your ideas. Saved results are not connected yet."
      actions={<PresetSwitch value={goal} onChange={setGoal} label="Compare as" />}
    >
      <div className="mb-6 grid gap-3 sm:grid-cols-2">
        {versions.map(({ name, result }) => (
          <div key={name} className={clsx('rounded-lg p-4', VERDICTS[result.verdict].soft)}>
            <p className="text-sm font-semibold">{name}</p>
            <p className={clsx('font-display text-3xl font-extrabold tabular-nums', VERDICTS[result.verdict].text)}>
              {VERDICTS[result.verdict].word} {result.score.toFixed(1)}
            </p>
          </div>
        ))}
      </div>

      <p className="mb-2 flex gap-5 text-sm text-muted">
        <span className="flex items-center gap-1.5">
          <i className="h-3 w-3 rounded-full border-2 border-muted bg-sheet" />
          First
        </span>
        <span className="flex items-center gap-1.5">
          <i className="h-3 w-3 rounded-full bg-brand" />
          Second
        </span>
      </p>
      <ul className="divide-y divide-line">
        {DIMENSIONS.map((d) => {
          const a = SAMPLE_PREVIOUS_SCORES[d.key];
          const b = SAMPLE_SCORES[d.key];
          const delta = b - a;
          return (
            <li key={d.key} className="grid grid-cols-[1fr_auto] items-center gap-x-6 gap-y-3 py-3.5 sm:grid-cols-[11rem_1fr_3.5rem]">
              <p className="text-sm font-semibold">{d.label}</p>
              <div
                className="relative order-last col-span-2 mx-2 h-1 rounded bg-line sm:order-none sm:col-span-1"
                role="img"
                aria-label={`From ${a} to ${b} out of 5`}
              >
                <span className="absolute h-1 bg-brand" style={{ left: left(Math.min(a, b)), width: left(Math.abs(delta)) }} />
                <span
                  className="absolute top-1/2 h-3.5 w-3.5 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-muted bg-sheet"
                  style={{ left: left(a) }}
                />
                <span className="absolute top-1/2 h-3.5 w-3.5 -translate-x-1/2 -translate-y-1/2 rounded-full bg-brand" style={{ left: left(b) }} />
              </div>
              <p className={clsx('text-right text-sm font-bold tabular-nums', delta > 0 ? 'text-go' : delta < 0 ? 'text-nogo' : 'text-muted')}>
                {delta > 0 ? '+' : ''}
                {delta.toFixed(1)}
              </p>
            </li>
          );
        })}
      </ul>
    </Panel>
  );
};

const IdeaRow: React.FC<{ idea: Idea }> = ({ idea }) => {
  const [open, setOpen] = useState(false);
  const [versions, setVersions] = useState<IdeaVersion[] | null>(null);
  const [error, setError] = useState('');

  const toggle = async () => {
    setOpen(!open);
    if (open || versions) return;
    setError('');
    try {
      setVersions(await api.getIdeaVersions(idea.id));
    } catch (err) {
      setError((err as Error).message);
    }
  };

  return (
    <li>
      <button
        type="button"
        onClick={toggle}
        aria-expanded={open}
        className="grid w-full grid-cols-[1fr_auto_auto] items-center gap-4 px-5 py-3.5 text-left text-sm hover:bg-mist/70"
      >
        <span className="truncate font-semibold">{idea.title}</span>
        <span className="badge bg-mist text-muted">{idea.source === 'own' ? 'Your idea' : 'Suggested'}</span>
        <ChevronDown className={clsx('h-4 w-4 text-muted transition-transform', open && 'rotate-180')} />
      </button>
      {open && (
        <div className="space-y-3 bg-mist/40 px-5 py-4">
          {error && (
            <p role="alert" className="notice-error">
              Could not load versions: {error}
            </p>
          )}
          {!versions && !error && <p className="text-sm text-muted">Loading versions</p>}
          {versions?.length === 0 && <p className="text-sm text-muted">No versions saved for this idea.</p>}
          {versions?.map((v) => (
            <div key={v.id} className="rounded-lg border border-line bg-sheet p-4">
              <p className="text-sm font-semibold">
                Version {v.version}
                <span className="font-normal text-muted">, {new Date(v.created_at).toLocaleDateString()}</span>
              </p>
              <p className="mt-1 whitespace-pre-line text-sm leading-relaxed">{v.text}</p>
            </div>
          ))}
        </div>
      )}
    </li>
  );
};

export const HistoryPage: React.FC = () => {
  const [ideas, setIdeas] = useState<Idea[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    api
      .getIdeas()
      .then(setIdeas)
      .catch((err) => setError(err.message))
      .finally(() => setIsLoading(false));
  }, []);

  return (
    <div className="page space-y-6">
      <PageHeader title="History" description="Ideas you have saved, and whether a revision made them stronger." />

      <Panel title="Saved ideas" bodyClassName="p-0">
        {error ? (
          <p role="alert" className="notice-error m-5">
            Could not load your ideas: {error}. Reload to try again.
          </p>
        ) : isLoading ? (
          <p className="p-5 text-sm text-muted">Loading your ideas</p>
        ) : ideas.length === 0 ? (
          <div className="px-5 py-12 text-center">
            <p className="font-semibold">No saved ideas yet</p>
            <p className="mt-1 text-sm text-muted">
              Results are not saved until the agents are connected.{' '}
              <Link to="/validate" className="link">
                Test an idea
              </Link>
            </p>
          </div>
        ) : (
          <ul className="divide-y divide-line">
            {ideas.map((idea) => (
              <IdeaRow key={idea.id} idea={idea} />
            ))}
          </ul>
        )}
      </Panel>

      <Comparison />
    </div>
  );
};
