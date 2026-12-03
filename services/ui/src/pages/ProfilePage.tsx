import React, { useEffect, useState } from 'react';
import { clsx } from 'clsx';
import { X } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { api } from '../services/api';
import { ComputeType, GoalType } from '../types';
import { DIMENSIONS, GOALS, PRESETS } from '../domain/verdict';
import { PageHeader } from '../components/Panel';

const COMPUTE: Array<{ id: ComputeType; title: string; desc: string }> = [
  { id: 'laptop', title: 'Laptop only', desc: 'Small models and hosted APIs.' },
  { id: 'free_gpu', title: 'Free GPU', desc: 'Colab or Kaggle, light training.' },
  { id: 'paid', title: 'Paid cloud GPU', desc: 'Larger training runs.' },
];

const Section: React.FC<{ title: string; hint: string; children: React.ReactNode }> = ({ title, hint, children }) => (
  <section className="grid gap-4 border-t border-line p-6 first:border-t-0 sm:p-6 md:grid-cols-[13rem_1fr] md:gap-8">
    <div>
      <h2 className="font-semibold">{title}</h2>
      <p className="mt-1 text-sm leading-relaxed text-muted">{hint}</p>
    </div>
    <div className="min-w-0">{children}</div>
  </section>
);

const Choice: React.FC<{ selected: boolean; onClick: () => void; title: string; desc: string }> = ({
  selected,
  onClick,
  title,
  desc,
}) => (
  <button
    type="button"
    aria-pressed={selected}
    onClick={onClick}
    className={clsx(
      'rounded-lg border p-4 text-left transition-colors',
      selected ? 'border-brand bg-brand-soft ring-1 ring-brand' : 'border-line hover:bg-mist',
    )}
  >
    <span className="block font-semibold">{title}</span>
    <span className="mt-1 block text-sm leading-snug text-muted">{desc}</span>
  </button>
);

interface TagInputProps {
  label: string;
  placeholder: string;
  tags: string[];
  onChange: (tags: string[]) => void;
}

const TagInput: React.FC<TagInputProps> = ({ label, placeholder, tags, onChange }) => {
  const [draft, setDraft] = useState('');
  const add = () => {
    const value = draft.trim();
    if (value && !tags.includes(value)) onChange([...tags, value]);
    setDraft('');
  };

  return (
    <div>
      <span className="label">{label}</span>
      <div className="flex gap-2">
        <input
          aria-label={label}
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter') {
              e.preventDefault();
              add();
            }
          }}
          placeholder={placeholder}
          className="field"
        />
        <button type="button" onClick={add} className="btn-quiet">
          Add
        </button>
      </div>
      {tags.length > 0 && (
        <ul className="mt-3 flex flex-wrap gap-2">
          {tags.map((tag) => (
            <li key={tag} className="flex items-center gap-1 rounded-full bg-mist py-1 pl-3 pr-1.5 text-sm font-semibold">
              {tag}
              <button
                type="button"
                onClick={() => onChange(tags.filter((t) => t !== tag))}
                aria-label={`Remove ${tag}`}
                className="rounded-full p-0.5 hover:text-nogo"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
};

export const ProfilePage: React.FC = () => {
  const { profile, refreshProfile } = useAuth();

  const [skills, setSkills] = useState<string[]>([]);
  const [interests, setInterests] = useState<string[]>([]);
  const [hours, setHours] = useState(20);
  const [weeks, setWeeks] = useState(12);
  const [teamSize, setTeamSize] = useState(1);
  const [compute, setCompute] = useState<ComputeType>('laptop');
  const [goal, setGoal] = useState<GoalType>('startup');
  const [isSaving, setIsSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!profile) return;
    setSkills(profile.skills || []);
    setInterests(profile.interests || []);
    // A new account stores 0 here, which means "not set yet".
    setHours(profile.hours_per_week || 20);
    setWeeks(profile.weeks_available || 12);
    setTeamSize(profile.team_size || 1);
    setCompute(profile.compute || 'laptop');
    setGoal(profile.goal || 'startup');
  }, [profile]);

  useEffect(() => {
    if (!saved) return;
    const id = setTimeout(() => setSaved(false), 3000);
    return () => clearTimeout(id);
  }, [saved]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsSaving(true);
    setError(null);
    setSaved(false);
    try {
      await api.updateProfile({
        skills,
        interests,
        hours_per_week: Number(hours),
        weeks_available: Number(weeks),
        team_size: Number(teamSize),
        compute,
        goal,
      });
      await refreshProfile();
      setSaved(true);
    } catch (err: any) {
      setError(err.message || 'Could not save your profile.');
    } finally {
      setIsSaving(false);
    }
  };

  const weights = PRESETS[goal].weights;

  return (
    <div className="page max-w-4xl space-y-6">
      <PageHeader
        title="Profile"
        description="An idea that suits one team can sink another. These answers decide how scores are weighted and what counts as feasible."
      />

      <form onSubmit={handleSubmit} className="sheet">
        <Section title="What you are building for" hint="This decides how much each score counts.">
          <div className="grid gap-3 sm:grid-cols-3">
            {GOALS.map((g) => (
              <Choice key={g} selected={goal === g} onClick={() => setGoal(g)} title={PRESETS[g].label} desc={PRESETS[g].summary} />
            ))}
          </div>
          <div className="mt-4 flex h-3 overflow-hidden rounded-full" aria-hidden="true">
            {DIMENSIONS.map((d) => (
              <span
                key={d.key}
                className="border-r-2 border-white transition-[width] duration-500"
                style={{ width: `${weights[d.key] * 100}%`, background: d.color }}
              />
            ))}
          </div>
          <ul className="mt-3 grid gap-x-4 gap-y-1 text-sm sm:grid-cols-2">
            {DIMENSIONS.map((d) => (
              <li key={d.key} className="flex items-center gap-2">
                <span className="h-2.5 w-2.5 shrink-0 rounded-sm" style={{ background: d.color }} />
                <span className="text-muted">{d.label}</span>
                <span className="ml-auto font-semibold tabular-nums">{Math.round(weights[d.key] * 100)}%</span>
              </li>
            ))}
          </ul>
        </Section>

        <Section title="Time and people" hint="Used to judge whether you can finish.">
          <label className="block">
            <span className="label">{hours} hours a week</span>
            <input type="range" min={1} max={80} value={hours} onChange={(e) => setHours(Number(e.target.value))} className="w-full accent-brand" />
          </label>
          <div className="mt-4 grid grid-cols-2 gap-4">
            <label>
              <span className="label">Weeks available</span>
              <input type="number" min={1} max={52} required value={weeks} onChange={(e) => setWeeks(Number(e.target.value))} className="field" />
            </label>
            <label>
              <span className="label">People on the team</span>
              <input type="number" min={1} max={20} required value={teamSize} onChange={(e) => setTeamSize(Number(e.target.value))} className="field" />
            </label>
          </div>
        </Section>

        <Section title="Computing power" hint="Some ideas need more than a laptop.">
          <div className="grid gap-3 sm:grid-cols-3">
            {COMPUTE.map((c) => (
              <Choice key={c.id} selected={compute === c.id} onClick={() => setCompute(c.id)} title={c.title} desc={c.desc} />
            ))}
          </div>
        </Section>

        <Section title="Skills and interests" hint="Press Enter to add each one.">
          <div className="space-y-5">
            <TagInput label="Skills" placeholder="Python, React, Postgres" tags={skills} onChange={setSkills} />
            <TagInput label="Fields you care about" placeholder="Developer tools, health, education" tags={interests} onChange={setInterests} />
          </div>
        </Section>

        <div className="sticky bottom-0 flex flex-wrap items-center justify-end gap-4 rounded-b-xl border-t border-line bg-sheet px-6 py-4">
          <p aria-live="polite" className="mr-auto text-sm font-semibold">
            {saved && <span className="text-go">Profile saved.</span>}
            {error && <span className="text-nogo">{error}</span>}
          </p>
          <button type="submit" disabled={isSaving} className="btn-primary px-8">
            {isSaving ? 'Saving profile' : 'Save profile'}
          </button>
        </div>
      </form>
    </div>
  );
};
