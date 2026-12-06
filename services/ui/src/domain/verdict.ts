// Names and colours for the screens. The rules live in services/verdict only.
// PRESETS shows config/weights.json to the user. A test keeps the two equal.
import { GoalType, VerdictType } from '../types';

export const DIMENSIONS = [
  { key: 'demand_pain', label: 'Demand and pain', hint: 'How badly people need it', color: '#3A6EA5' },
  { key: 'competition', label: 'Competitive room', hint: 'Higher means less crowded', color: '#D9690F' },
  { key: 'feasibility', label: 'Feasibility', hint: 'Can this team build it in time', color: '#0891B2' },
  { key: 'risk', label: 'Safety from risk', hint: 'Higher means fewer legal or platform risks', color: '#7A9A12' },
  { key: 'differentiation', label: 'Differentiation', hint: 'How hard it is to copy', color: '#C8328F' },
  { key: 'learning', label: 'Learning value', hint: 'What you gain by building it', color: '#8B5CF6' },
] as const;

export type DimensionKey = (typeof DIMENSIONS)[number]['key'];
export type Scores = Record<DimensionKey, number>;

export const labelOf = (key: string) => DIMENSIONS.find((d) => d.key === key)?.label ?? key;

interface Preset {
  label: string;
  summary: string;
  weights: Scores; // fractions that add up to 1
  tGo: number;
  tNo: number;
  floor: number;
}

const THRESHOLDS = { tGo: 70, tNo: 50, floor: 1.5 };

export const PRESETS: Record<GoalType, Preset> = {
  startup: {
    label: 'Startup',
    summary: 'Demand, competition and differentiation count most.',
    weights: { demand_pain: 0.25, competition: 0.2, feasibility: 0.15, risk: 0.15, differentiation: 0.2, learning: 0.05 },
    ...THRESHOLDS,
  },
  portfolio: {
    label: 'Portfolio',
    summary: 'Feasibility and learning count most.',
    weights: { demand_pain: 0.15, competition: 0.15, feasibility: 0.25, risk: 0.1, differentiation: 0.15, learning: 0.2 },
    ...THRESHOLDS,
  },
  course_project: {
    label: 'Course project',
    summary: 'Finishing on time counts most.',
    weights: { demand_pain: 0.1, competition: 0.1, feasibility: 0.35, risk: 0.1, differentiation: 0.15, learning: 0.2 },
    ...THRESHOLDS,
  },
};

export const GOALS = Object.keys(PRESETS) as GoalType[];

export const points = (score: number, weight: number) => weight * (score / 5) * 100;

export const VERDICTS: Record<VerdictType, { word: string; meaning: string; text: string; soft: string }> = {
  GO: { word: 'Go', meaning: 'It clears the bar. Build the smallest version and test it.', text: 'text-go', soft: 'bg-go-soft' },
  PIVOT: { word: 'Pivot', meaning: 'There is something here, but not in this shape yet.', text: 'text-pivot', soft: 'bg-pivot-soft' },
  'NO-GO': { word: 'No-go', meaning: 'It does not clear the bar. Rethink the problem or the plan.', text: 'text-nogo', soft: 'bg-nogo-soft' },
  INSUFFICIENT_EVIDENCE: { word: 'Not enough evidence', meaning: 'There is too little evidence to judge.', text: 'text-muted', soft: 'bg-mist' },
};
