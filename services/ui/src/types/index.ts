export type ComputeType = 'laptop' | 'free_gpu' | 'paid';
export type GoalType = 'startup' | 'portfolio' | 'course_project';
export type IdeaSource = 'own' | 'generated';
export type VerdictType = 'GO' | 'PIVOT' | 'NO-GO' | 'INSUFFICIENT_EVIDENCE';

export interface User {
  id: string;
  email: string;
}

export interface Profile {
  user_id: string;
  skills: string[];
  hours_per_week: number;
  weeks_available: number;
  team_size: number;
  compute: ComputeType;
  goal: GoalType;
  interests: string[];
}

export interface Idea {
  id: string;
  user_id: string;
  title: string;
  source: IdeaSource;
  latest: { version: number; verdict: VerdictType; score: number; confidence: number; stability: string } | null;
}

export interface Score {
  dimension: string;
  score: number | null;
  confidence: number;
  evidence_ids: string[];
  reason: string;
  model?: string | null;
}

export interface Evidence {
  evidence_id: string;
  title?: string | null;
  quote: string;
  source: string;
  url?: string | null;
}

export interface ClaimCheck {
  dimension: string;
  supported: boolean | null;
  reason: string;
}

export interface Verdict {
  verdict: VerdictType;
  stability: string;
  score: number;
  confidence: number;
  gates: Record<string, string>;
  weights: Record<string, number>; // percent
  thresholds: { T_go: number; T_no: number; floor: number };
  scores: Score[];
  sensitivity?: { runs: number; flipped: number; flips: string[] } | null;
  what_would_make_go: Array<{ change: string; new_score?: number | null }>;
  missing: string[];
  reason: string;
  versions?: Record<string, string>;
  evidence?: Evidence[];
  claim_checks?: ClaimCheck[];
  objections?: Array<{ dimension: string; text: string }>;
}

export interface IdeaVersion {
  id: string;
  idea_id: string;
  version: number;
  text: string;
  created_at: string;
  run_id: string | null;
  verdict: Verdict | null;
}

export type RunStatus =
  | 'queued'
  | 'running'
  | 'waiting_clarification'
  | 'waiting_approval'
  | 'completed'
  | 'failed';

export interface RankedIdea {
  run_id: string;
  idea_id?: string;
  idea: { title: string; description: string; niche?: string | null };
  verdict: VerdictType;
  score: number;
  reason: string;
}

export interface Run {
  run_id: string;
  kind: 'validate' | 'discover';
  idea_id: string | null;
  status: RunStatus;
  version?: number;
  question?: string | null;
  approval?: { estimated_cost_usd: number; spent_usd: number; reason: string } | null;
  verdict?: Verdict | null;
  evidence?: Evidence[];
  claim_checks?: ClaimCheck[];
  objections?: Array<{ dimension: string; text: string }>;
  ranked_ideas?: RankedIdea[];
  current_cost_usd?: number;
  error?: string | null;
}

export interface RunEvent {
  type: string;
  timestamp?: number;
  spend_usd?: number;
  data?: Record<string, unknown>;
}

export interface Comparison {
  idea_id: string;
  title: string;
  version: number;
  verdict: VerdictType;
  score: number;
  confidence: number;
  scores: Record<string, number | null>;
}
