import React, { useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { api } from '../services/api';
import { useAuth } from '../context/AuthContext';
import { PRESETS } from '../domain/verdict';
import { PageHeader, Panel } from '../components/Panel';
import { RunView } from '../components/RunView';

export const DiscoverPage: React.FC = () => {
  const { profile } = useAuth();
  const [params, setParams] = useSearchParams();
  const runId = params.get('run');
  const [niche, setNiche] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const open = (id: string) => setParams({ run: id });

  const search = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError('');
    try {
      open((await api.discover(niche.trim())).run_id);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="page space-y-6">
      <PageHeader
        title="Discover"
        description="The agents look for gaps in the collected evidence, propose ideas for your profile and validate each one."
      />

      <Panel>
        <form onSubmit={search} className="flex flex-col gap-2 sm:flex-row">
          <input
            aria-label="Field or keyword (optional)"
            value={niche}
            onChange={(e) => setNiche(e.target.value)}
            maxLength={200}
            placeholder="Optional field, for example developer tools"
            className="field h-10 flex-1"
          />
          <button type="submit" disabled={busy} className="btn-primary h-10 px-5">
            {busy ? 'Starting' : 'Find ideas'}
          </button>
        </form>
        <p className="mt-3 text-sm text-muted">
          Matching to: {PRESETS[profile?.goal || 'startup'].label.toLowerCase()} goal,{' '}
          {profile?.hours_per_week ? `${profile.hours_per_week} hours a week` : 'weekly hours not set'}.{' '}
          <Link to="/profile" className="link">
            Edit profile
          </Link>
        </p>
      </Panel>

      {error && (
        <p role="alert" className="notice-error">
          {error}
        </p>
      )}
      {runId && <RunView key={runId} runId={runId} onOpen={open} />}
    </div>
  );
};
