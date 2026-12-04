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
