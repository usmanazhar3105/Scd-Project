import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { clsx } from 'clsx';
import { ChevronDown } from 'lucide-react';
import { api } from '../services/api';
import { Comparison, Idea, IdeaVersion } from '../types';
import { PageHeader, Panel } from '../components/Panel';
import { VerdictCard } from '../components/VerdictCard';
import { DIMENSIONS, VERDICTS } from '../domain/verdict';

const Version: React.FC<{ version: IdeaVersion }> = ({ version }) => (
  <div className="rounded-lg border border-line bg-sheet p-4">
    <p className="text-sm font-semibold">
      Version {version.version}
      <span className="font-normal text-muted">, {new Date(version.created_at).toLocaleDateString()}</span>
    </p>
    <p className="mt-1 whitespace-pre-line text-sm leading-relaxed">{version.text}</p>
    {version.verdict && (
      <details className="mt-3">
        <summary className={clsx('cursor-pointer font-semibold', VERDICTS[version.verdict.verdict].text)}>
          {VERDICTS[version.verdict.verdict].word} {version.verdict.score.toFixed(1)}
        </summary>
        <div className="mt-3">
          <VerdictCard card={version.verdict} />
        </div>
      </details>
    )}
  </div>
);

interface RowProps {
  idea: Idea;
  selected: boolean;
  onSelect: (selected: boolean) => void;
}

const IdeaRow: React.FC<RowProps> = ({ idea, selected, onSelect }) => {
  const navigate = useNavigate();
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

  const revalidate = async () => {
    setError('');
    try {
      const started = await api.validate({ idea_id: idea.id });
      navigate(`/validate?run=${started.run_id}`);
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const latest = idea.latest;

  return (
    <li>
      <div className="flex items-center gap-3 px-5">
        <input
          type="checkbox"
          aria-label={`Compare ${idea.title}`}
          checked={selected}
          disabled={!latest}
          onChange={(e) => onSelect(e.target.checked)}
        />
        <button type="button" onClick={toggle} aria-expanded={open} className="flex flex-1 items-center gap-4 py-3.5 text-left text-sm">
          <span className="flex-1 truncate font-semibold">{idea.title}</span>
          <span className="badge bg-mist text-muted">{idea.source === 'own' ? 'Your idea' : 'Suggested'}</span>
          <span className={clsx('w-28 text-right font-semibold', latest && VERDICTS[latest.verdict].text)}>
            {latest ? `${VERDICTS[latest.verdict].word} ${latest.score.toFixed(1)}` : 'No verdict'}
          </span>
          <ChevronDown className={clsx('h-4 w-4 text-muted transition-transform', open && 'rotate-180')} />
        </button>
      </div>
      {open && (
        <div className="space-y-3 bg-mist/40 px-5 py-4">
          {error && (
            <p role="alert" className="notice-error">
              {error}
            </p>
          )}
          {!versions && !error && <p className="text-sm text-muted">Loading versions</p>}
          {versions?.map((v) => <Version key={v.id} version={v} />)}
          <button type="button" className="btn-quiet" onClick={revalidate}>
            Validate or open the latest version
          </button>
        </div>
      )}
    </li>
  );
};

const CompareTable: React.FC<{ rows: Comparison[] }> = ({ rows }) => (
  <Panel title="Comparison">
    <div className="overflow-x-auto">
      <table className="w-full text-left text-sm">
        <thead>
          <tr>
            <th scope="col" className="py-2 pr-4">
              Measure
            </th>
            {rows.map((r) => (
              <th scope="col" key={r.idea_id} className="py-2 pr-4">
                {r.title} (v{r.version})
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-line">
          <tr>
            <th scope="row" className="py-2 pr-4 font-semibold">
              Verdict
            </th>
            {rows.map((r) => (
              <td key={r.idea_id} className={clsx('py-2 pr-4 font-semibold', VERDICTS[r.verdict].text)}>
                {VERDICTS[r.verdict].word} {r.score.toFixed(1)}
              </td>
            ))}
          </tr>
          {DIMENSIONS.map((d) => (
            <tr key={d.key}>
              <th scope="row" className="py-2 pr-4 font-normal text-muted">
                {d.label}
              </th>
              {rows.map((r) => (
                <td key={r.idea_id} className="py-2 pr-4 tabular-nums">
                  {r.scores[d.key] ?? 'No score'}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  </Panel>
);

export const HistoryPage: React.FC = () => {
  const [ideas, setIdeas] = useState<Idea[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState('');
  const [selected, setSelected] = useState<string[]>([]);
  const [rows, setRows] = useState<Comparison[]>([]);

  useEffect(() => {
    api
      .getIdeas()
      .then(setIdeas)
      .catch((err) => setError(err.message))
      .finally(() => setIsLoading(false));
  }, []);

  const compare = async () => {
    setError('');
    try {
      setRows((await api.compare(selected)).ideas);
    } catch (err) {
      setError((err as Error).message);
    }
  };

  return (
    <div className="page space-y-6">
      <PageHeader title="History" description="Your ideas, their versions and verdicts. Tick two to five ideas to compare them." />

      {error && (
        <p role="alert" className="notice-error">
          {error}
        </p>
      )}

      <Panel
        title="Saved ideas"
        bodyClassName="p-0"
        actions={
          <button type="button" className="btn-primary" disabled={selected.length < 2 || selected.length > 5} onClick={compare}>
            Compare {selected.length || ''}
          </button>
        }
      >
        {isLoading ? (
          <p className="p-5 text-sm text-muted">Loading your ideas</p>
        ) : ideas.length === 0 ? (
          <div className="px-5 py-12 text-center">
            <p className="font-semibold">No saved ideas yet</p>
            <p className="mt-1 text-sm text-muted">
              <Link to="/validate" className="link">
                Test an idea
              </Link>
            </p>
          </div>
        ) : (
          <ul className="divide-y divide-line">
            {ideas.map((idea) => (
              <IdeaRow
                key={idea.id}
                idea={idea}
                selected={selected.includes(idea.id)}
                onSelect={(on) => setSelected(on ? [...selected, idea.id] : selected.filter((id) => id !== idea.id))}
              />
            ))}
          </ul>
        )}
      </Panel>

      {rows.length > 0 && <CompareTable rows={rows} />}
    </div>
  );
};
