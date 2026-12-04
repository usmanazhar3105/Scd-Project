// Placeholder results. The UI is not yet connected to the agent services,
// so every screen that uses this data says so.
import { Scores } from './verdict';

export const SAMPLE_IDEA =
  'A checker that warns backend engineers about slow PostgreSQL queries during code review, before the queries reach production.';

export const SAMPLE_SCORES: Scores = {
  demand_pain: 3.4,
  competition: 2.6,
  feasibility: 4.2,
  risk: 3.2,
  differentiation: 3.0,
  learning: 4.4,
};

export const SAMPLE_PREVIOUS_SCORES: Scores = {
  demand_pain: 3.0,
  competition: 2.0,
  feasibility: 3.1,
  risk: 2.4,
  differentiation: 2.8,
  learning: 4.2,
};

export const SAMPLE_RISKS = [
  'Teams may refuse to give a new tool access to their database.',
  'An established monitoring product could add the same check.',
];

export const SAMPLE_EVIDENCE = [
  { title: 'Developer forum post', excerpt: 'We only find the missing index after the page is already slow for customers.' },
  { title: 'Issue tracker thread', excerpt: 'It would help if the pull request told us a query will scan the whole table.' },
];

export const SAMPLE_STEPS = [
  { agent: 'Orchestrator', does: 'Loads the rubrics', cost: 0.0012 },
  { agent: 'Scouts', does: 'Search forums and code hosts', cost: 0.0085 },
  { agent: 'Analyst', does: 'Compares similar products', cost: 0.0064 },
  { agent: 'Validators', does: 'Score six dimensions', cost: 0.0125 },
  { agent: 'Critic', does: 'Checks every claim', cost: 0.0042 },
  { agent: 'Verdict', does: 'Applies your weights', cost: 0 },
];

export const SAMPLE_QUESTION = {
  question: 'How would you charge for it, and where would it run?',
  context: 'Teams are often unwilling to send database details to a hosted service.',
};
