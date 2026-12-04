import React, { useEffect, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Search } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { PRESETS } from '../domain/verdict';
import { PageHeader, Panel } from '../components/Panel';

const SAMPLE_OPPORTUNITIES = [
  {
    id: 'disc-1',
    title: 'Write incident reports from the chat and alerts you already have',
    niche: 'DevOps and reliability',
    targetUser: 'engineers who are on call at growing software companies',
    pain: 'After an outage, someone spends hours piecing the story together from chat, dashboards and pager history.',
    fit: 94,
    stack: ['Python', 'FastAPI', 'Slack API', 'Postgres'],
  },
  {
    id: 'disc-2',
    title: 'A test bench for AI agents that call tools',
    niche: 'AI evaluation',
    targetUser: 'teams shipping products built on language models',
    pain: 'Multi-step agents are tested with fragile mocks that never cover the ways real services fail.',
    fit: 91,
    stack: ['Python', 'Docker', 'FastAPI'],
  },
  {
    id: 'disc-3',
    title: 'Catch slow database queries during code review',
    niche: 'Database performance',
    targetUser: 'backend engineers and database administrators',
    pain: 'Generated queries quietly scan whole tables and nobody notices until production slows down.',
    fit: 88,
    stack: ['Postgres', 'Python', 'OpenTelemetry'],
  },
];

export const DiscoverPage: React.FC = () => {
  const { profile } = useAuth();
  const navigate = useNavigate();

  const [niche, setNiche] = useState('');
  const [isSearching, setIsSearching] = useState(false);
  const [results, setResults] = useState<typeof SAMPLE_OPPORTUNITIES>([]);
  const timer = useRef<ReturnType<typeof setTimeout>>();

  useEffect(() => () => clearTimeout(timer.current), []);

  const search = (e: React.FormEvent) => {
    e.preventDefault();
    if (!niche.trim()) return;
    setResults([]);
    setIsSearching(true);
    clearTimeout(timer.current);
    timer.current = setTimeout(() => {
      setResults(SAMPLE_OPPORTUNITIES);
      setIsSearching(false);
    }, 1200);
  };

  const validate = (idea: (typeof SAMPLE_OPPORTUNITIES)[number]) =>
    navigate('/validate', {
      state: {
        prefilledText: `${idea.title}\n\nTarget customer: ${idea.targetUser}\nCore problem: ${idea.pain}\nNiche: ${idea.niche}`,
      },
    });

  return (
    <div className="page space-y-6">
      <PageHeader title="Discover" description="Name a field you care about and get problems worth solving, matched to your profile." />

      <Panel>
        <form onSubmit={search} className="flex flex-col gap-2 sm:flex-row">
          <label className="relative flex-1">
            <span className="sr-only">Field or keyword</span>
            <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" aria-hidden="true" />
            <input
              required
              value={niche}
              onChange={(e) => setNiche(e.target.value)}
              placeholder="Try “developer tools” or “student life”"
              className="field h-10 pl-9"
            />
          </label>
          <button type="submit" disabled={isSearching} className="btn-primary h-10 px-5">
            {isSearching ? 'Searching' : 'Find ideas'}
          </button>
        </form>
        <p className="mt-3 text-sm text-muted">
          Matching to: {PRESETS[profile?.goal || 'startup'].label.toLowerCase()} goal,{' '}
          {profile?.hours_per_week ? `${profile.hours_per_week} hours a week` : 'weekly hours not set'},{' '}
          {profile?.skills?.length ? profile.skills.slice(0, 5).join(', ') : 'no skills listed'}.{' '}
          <Link to="/profile" className="link">
            Edit profile
          </Link>
        </p>
      </Panel>

      {isSearching && (
        <div className="sheet animate-pulse space-y-4 p-6" role="status" aria-label="Searching">
          {[80, 64, 72].map((w) => (
            <div key={w} className="h-4 rounded bg-mist" style={{ width: `${w}%` }} />
          ))}
        </div>
      )}

      {results.length > 0 && (
        <Panel
          title={`${results.length} suggested ideas`}
          description="Fixed examples. Search is not connected to the scout agents yet."
          bodyClassName="p-0"
        >
          <ul className="divide-y divide-line" aria-live="polite">
            {results.map((idea) => (
              <li key={idea.id} className="grid gap-4 p-5 md:grid-cols-[4.5rem_1fr_auto] md:items-center">
                <p className="text-center">
                  <span className="block font-display text-3xl font-extrabold leading-none tabular-nums text-brand">{idea.fit}</span>
                  <span className="mt-1 block text-xs text-muted">fit of 100</span>
                </p>
                <div className="min-w-0">
                  <p className="text-xs font-semibold text-muted">{idea.niche}</p>
                  <h3 className="mt-0.5 font-semibold">{idea.title}</h3>
                  <p className="mt-1 max-w-2xl text-sm leading-relaxed">{idea.pain}</p>
                  <p className="mt-1 text-sm text-muted">For {idea.targetUser}.</p>
                  <ul className="mt-3 flex flex-wrap gap-1.5" aria-label="Suggested tools">
                    {idea.stack.map((t) => (
                      <li key={t} className="badge bg-mist text-ink">
                        {t}
                      </li>
                    ))}
                  </ul>
                </div>
                <button type="button" onClick={() => validate(idea)} className="btn-quiet">
                  Test this idea
                </button>
              </li>
            ))}
          </ul>
        </Panel>
      )}

      {results.length === 0 && !isSearching && (
        <div className="rounded-xl border border-dashed border-line px-6 py-14 text-center">
          <p className="font-semibold">No ideas yet</p>
          <p className="mt-1 text-sm text-muted">
            Enter a field above, or{' '}
            <Link to="/validate" className="link">
              test one of your own
            </Link>
            .
          </p>
        </div>
      )}
    </div>
  );
};
