import React from 'react';
import { clsx } from 'clsx';
import { GOALS, PRESETS } from '../domain/verdict';
import { GoalType } from '../types';

interface Props {
  value: GoalType;
  onChange: (goal: GoalType) => void;
  label: string;
}

export const PresetSwitch: React.FC<Props> = ({ value, onChange, label }) => (
  <div role="group" aria-label={label} className="inline-flex flex-wrap gap-0.5 rounded-lg bg-mist p-0.5">
    {GOALS.map((goal) => (
      <button
        key={goal}
        type="button"
        aria-pressed={value === goal}
        onClick={() => onChange(goal)}
        className={clsx(
          'rounded-md px-3 py-1.5 text-sm font-semibold transition-colors',
          value === goal ? 'bg-sheet text-ink shadow-sm ring-1 ring-line' : 'text-muted hover:text-ink',
        )}
      >
        {PRESETS[goal].label}
      </button>
    ))}
  </div>
);
