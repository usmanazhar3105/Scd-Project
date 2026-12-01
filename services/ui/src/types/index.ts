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
}

export interface IdeaVersion {
  id: string;
  idea_id: string;
  version: number;
  text: string;
  created_at: string;
}

export interface DimensionScore {
  id?: string;
  dimension: string;
  score: number; // 0-100
  conf: number;  // 0-1
  evidence: {
    sources?: string[];
    quotes?: string[];
    signals?: Record<string, any>;
    url?: string;
    description?: string;
    [key: string]: any;
  };
}

export interface VerdictData {
  id?: string;
  version_id?: string;
  verdict: VerdictType;
  score: number;
  confidence: number;
  stability: 'High Stability' | 'Moderate Stability' | 'Volatile / Signal-Sensitive';
  dimensions: DimensionScore[];
  whatWouldMakeItGo: string[];
  keyRisks: string[];
  citations: Array<{ title: string; source: string; url?: string; excerpt: string }>;
}

export interface ToolCallLog {
  id: string;
  agent: string;
  tool: string;
  args?: string;
  status: 'running' | 'completed' | 'failed';
  durationMs?: number;
  costUSD?: number;
  timestamp: string;
}

export interface ClarifyingQuestion {
  runId: string;
  questionId?: string;
  question: string;
  context?: string;
}
