// Browser copy of the deterministic rules in services/verdict/src/engine.py,
// with presets from config/weights.json. If either changes, change this too.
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
export type Scores = Record<DimensionKey, number>; // each 0 to 5

interface Preset {
  label: string;
  summary: string;
  weights: Scores;
  tGo: number;
  tNo: number;
  floor: number;
}

export const PRESETS: Record<GoalType, Preset> = {
  startup: {
    label: 'Startup',
    summary: 'Demand and differentiation count most.',
    weights: { demand_pain: 0.25, competition: 0.15, feasibility: 0.15, risk: 0.15, differentiation: 0.2, learning: 0.1 },
    tGo: 70,
    tNo: 50,
    floor: 1.5,
  },
  portfolio: {
    label: 'Portfolio',
    summary: 'Learning, feasibility and originality count most.',
    weights: { demand_pain: 0.15, competition: 0.1, feasibility: 0.2, risk: 0.1, differentiation: 0.2, learning: 0.25 },
    tGo: 65,
    tNo: 45,
    floor: 1.5,
  },
  course_project: {
    label: 'Course project',
    summary: 'Finishing on time counts most.',
    weights: { demand_pain: 0.15, competition: 0.1, feasibility: 0.3, risk: 0.1, differentiation: 0.15, learning: 0.2 },
    tGo: 60,
    tNo: 40,
    floor: 1.5,
  },
};

export const GOALS = Object.keys(PRESETS) as GoalType[];

export const points = (score: number, weight: number) => weight * (score / 5) * 100;

export const weightedTotal = (scores: Scores, weights: Scores) =>
  DIMENSIONS.reduce((sum, d) => sum + points(scores[d.key], weights[d.key]), 0);

function decide(scores: Scores, weights: Scores, p: Preset): VerdictType {
  const final = Math.round(weightedTotal(scores, weights) * 10000) / 10000;
  const belowFloor = DIMENSIONS.some((d) => scores[d.key] < p.floor);
  if (final >= p.tGo && !belowFloor) return 'GO';
  return final >= p.tNo ? 'PIVOT' : 'NO-GO';
}

export interface Evaluation {
  verdict: VerdictType;
  score: number;
  borderline: boolean;
  fixes: Array<{ key: DimensionKey; from: number; to: number; newScore: number }>;
  blockedBy?: string;
}

export function evaluate(scores: Scores, goal: GoalType): Evaluation {
  const p = PRESETS[goal];

  // Hard gates from the engine. Its evidence gate needs live source ids, so that one stays server-side.
  const blockedBy =
    scores.feasibility < 1.5
      ? 'Feasibility is under 1.5.'
      : scores.risk === 0
        ? 'There is a fatal risk.'
        : scores.competition < 1.5 && scores.differentiation < 3
          ? 'The market is crowded and the idea is too similar.'
          : undefined;
  if (blockedBy) return { verdict: 'NO-GO', score: 0, borderline: false, fixes: [], blockedBy };

  const score = weightedTotal(scores, p.weights);
  const verdict = decide(scores, p.weights, p);

  // Sensitivity: each weight up and down 20% (renormalised), and each score up and down 1.
  const flipsOnWeight = DIMENSIONS.some((d) =>
    [0.8, 1.2].some((factor) => {
      const w: Scores = { ...p.weights, [d.key]: p.weights[d.key] * factor };
      const sum = DIMENSIONS.reduce((s, x) => s + w[x.key], 0);
      DIMENSIONS.forEach((x) => (w[x.key] /= sum));
      return decide(scores, w, p) !== verdict;
    }),
  );
  const flipsOnScore = DIMENSIONS.some((d) =>
    [-1, 1].some((delta) => {
      const next = { ...scores, [d.key]: Math.max(0, Math.min(5, scores[d.key] + delta)) };
      return decide(next, p.weights, p) !== verdict;
    }),
  );

  const fixes =
    verdict === 'GO'
      ? []
      : DIMENSIONS.flatMap((d) => {
          const next = { ...scores, [d.key]: Math.min(5, scores[d.key] + 1) };
          return decide(next, p.weights, p) === 'GO'
            ? [{ key: d.key, from: scores[d.key], to: next[d.key], newScore: weightedTotal(next, p.weights) }]
            : [];
        });

  return { verdict, score, borderline: flipsOnWeight || flipsOnScore, fixes };
}

export const VERDICTS: Record<VerdictType, { word: string; meaning: string; text: string; soft: string }> = {
  GO: { word: 'Go', meaning: 'It clears the bar. Build the smallest version and test it.', text: 'text-go', soft: 'bg-go-soft' },
  PIVOT: { word: 'Pivot', meaning: 'There is something here, but not in this shape yet.', text: 'text-pivot', soft: 'bg-pivot-soft' },
  'NO-GO': { word: 'No-go', meaning: 'It does not clear the bar. Rethink the problem or the plan.', text: 'text-nogo', soft: 'bg-nogo-soft' },
  INSUFFICIENT_EVIDENCE: { word: 'Not enough evidence', meaning: 'Too few independent sources to judge.', text: 'text-muted', soft: 'bg-mist' },
};
