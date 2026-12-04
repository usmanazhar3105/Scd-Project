import React, { useEffect, useRef, useState } from 'react';
import { useLocation } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { api } from '../services/api';
import { GoalType } from '../types';
import { VerdictCard } from '../components/VerdictCard';
import { LiveProgressPanel } from '../components/LiveProgressPanel';
import { ClarifyingQuestionModal } from '../components/ClarifyingQuestionModal';
import { PresetSwitch } from '../components/PresetSwitch';
import { PageHeader } from '../components/Panel';
import { SAMPLE_IDEA, SAMPLE_QUESTION, SAMPLE_SCORES, SAMPLE_STEPS } from '../domain/sample';

type Status = 'idle' | 'running' | 'waiting' | 'done';

const STEP_MS = 900;
const QUESTION_AFTER = 3; // steps finished when the run asks its question

export const ValidatePage: React.FC = () => {
  const { profile } = useAuth();
  const location = useLocation();

  const autoStart = Boolean(location.state?.autoStart && location.state?.prefilledText);
  const [ideaText, setIdeaText] = useState<string>(location.state?.prefilledText ?? '');
  const [goal, setGoal] = useState<GoalType>(profile?.goal || 'startup');
  const [status, setStatus] = useState<Status>(autoStart ? 'running' : 'idle');
  const [completed, setCompleted] = useState(0);
  const [elapsed, setElapsed] = useState(0);
  const [asked, setAsked] = useState(false);
  const runId = useRef(autoStart ? `run_${Date.now().toString(36)}` : '');

  useEffect(() => {
    if (profile?.goal) setGoal(profile.goal);
  }, [profile?.goal]);

  useEffect(() => {
    if (status !== 'running') return;
    const clock = setInterval(() => setElapsed((t) => t + 0.1), 100);
    return () => clearInterval(clock);
  }, [status]);

  // Sample run: advance one step at a time, and stop while a question is open.
  useEffect(() => {
    if (status !== 'running') return;
    const next = setTimeout(() => {
      const done = completed + 1;
      setCompleted(done);
      if (done === QUESTION_AFTER && !asked) setStatus('waiting');
      else if (done === SAMPLE_STEPS.length) setStatus('done');
    }, STEP_MS);
    return () => clearTimeout(next);
  }, [status, completed, asked]);

  const busy = status === 'running' || status === 'waiting';
  const words = ideaText.trim() ? ideaText.trim().split(/\s+/).length : 0;

  const start = (e: React.FormEvent) => {
    e.preventDefault();
    if (!ideaText.trim() || busy) return;
    runId.current = `run_${Date.now().toString(36)}`;
    setCompleted(0);
    setElapsed(0);
    setAsked(false);
    setStatus('running');
  };

  const reset = () => {
    setIdeaText('');
    setStatus('idle');
    setCompleted(0);
  };

  const resume = () => {
    setAsked(true);
    setStatus('running');
  };

  const answer = async (text: string) => {
    await api.submitAnswer(runId.current, text, SAMPLE_QUESTION.question);
    resume();
  };

  const cost = SAMPLE_STEPS.slice(0, completed).reduce((s, step) => s + step.cost, 0);

  return (
    <div className="page max-w-5xl space-y-6">
      <PageHeader
        title="Validate an idea"
        description="Describe who it is for, what hurts today and what you would build. The agents score it on six dimensions and weigh them against your goal."
      />

      <p className="notice-sample">
        <strong>Sample mode.</strong> The agents are not connected yet, so every run returns the same example scores,
        whatever you type. The weighting and verdict rules are the real ones.
      </p>

      <form onSubmit={start} className="sheet overflow-hidden">
        <div className="p-5">
          <label htmlFor="idea" className="label">
            Idea description
          </label>
          <textarea
            id="idea"
            rows={6}
            required
            value={ideaText}
            onChange={(e) => setIdeaText(e.target.value)}
            placeholder={`For example: ${SAMPLE_IDEA}`}
            className="field resize-y text-[15px] leading-relaxed"
          />
          <p className="mt-2 text-xs text-muted">
            {words} {words === 1 ? 'word' : 'words'}. Aim for at least 50 so the agents have enough to go on.
          </p>
        </div>
        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line bg-mist/60 px-5 py-3">
          <div className="flex flex-wrap items-center gap-3">
            <span className="text-sm font-semibold">Judge it as</span>
            <PresetSwitch value={goal} onChange={setGoal} label="Judge the idea as" />
          </div>
          <div className="flex gap-2">
            <button type="button" onClick={reset} disabled={!ideaText && status === 'idle'} className="btn-quiet">
              Clear
            </button>
            <button type="submit" disabled={busy || !ideaText.trim()} className="btn-primary">
              {busy ? 'Testing' : 'Test this idea'}
            </button>
          </div>
        </div>
      </form>

      {status !== 'idle' && <LiveProgressPanel completed={completed} status={status} cost={cost} elapsed={elapsed} />}

      {status === 'done' && <VerdictCard scores={SAMPLE_SCORES} goal={goal} onGoalChange={setGoal} />}

      {status === 'waiting' && <ClarifyingQuestionModal {...SAMPLE_QUESTION} onSubmit={answer} onSkip={resume} />}
    </div>
  );
};
