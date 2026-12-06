import React, { useState } from 'react';
import { Link, useLocation, useSearchParams } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { api } from '../services/api';
import { PRESETS } from '../domain/verdict';
import { PageHeader } from '../components/Panel';
import { RunView } from '../components/RunView';

export const ValidatePage: React.FC = () => {
  const { profile } = useAuth();
  const location = useLocation();
  const [params, setParams] = useSearchParams();
  const runId = params.get('run');

  const [title, setTitle] = useState('');
  const [description, setDescription] = useState<string>(location.state?.prefilledText ?? '');
  const [niche, setNiche] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [cached, setCached] = useState(false);

  const open = (id: string) => setParams({ run: id });

  const start = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError('');
    try {
      const started = await api.validate({
        title: title.trim() || description.trim().split('\n')[0].slice(0, 80),
        description: description.trim(),
        niche: niche.trim() || undefined,
      });
      setCached(started.cache_hit);
      open(started.run_id);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="page max-w-5xl space-y-6">
      <PageHeader
        title="Validate an idea"
        description="Describe who it is for, what hurts today and what you would build. The agents score it on six dimensions and weigh them against your goal."
      />

      <form onSubmit={start} className="sheet overflow-hidden">
        <div className="space-y-4 p-5">
          <div className="grid gap-4 sm:grid-cols-2">
            <label>
              <span className="label">Title</span>
              <input value={title} onChange={(e) => setTitle(e.target.value)} maxLength={255} className="field" />
            </label>
            <label>
              <span className="label">Niche (optional)</span>
              <input value={niche} onChange={(e) => setNiche(e.target.value)} maxLength={100} className="field" />
            </label>
          </div>
          <label className="block">
            <span className="label">Idea description</span>
            <textarea
              rows={6}
              required
              maxLength={4000}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              className="field resize-y text-[15px] leading-relaxed"
            />
          </label>
        </div>
        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line bg-mist/60 px-5 py-3">
          <p className="text-sm text-muted">
            Judged for a {PRESETS[profile?.goal || 'startup'].label.toLowerCase()} goal.{' '}
            <Link to="/profile" className="link">
              Change in profile
            </Link>
          </p>
          <button type="submit" disabled={busy || !description.trim()} className="btn-primary">
            {busy ? 'Starting' : 'Test this idea'}
          </button>
        </div>
      </form>

      {error && (
        <p role="alert" className="notice-error">
          {error}
        </p>
      )}
      {cached && (
        <p className="text-sm font-semibold text-muted" role="status">
          This is a saved result: the idea, your profile, the rubrics and the weights did not change.
        </p>
      )}
      {runId && <RunView key={runId} runId={runId} onOpen={open} />}
    </div>
  );
};
