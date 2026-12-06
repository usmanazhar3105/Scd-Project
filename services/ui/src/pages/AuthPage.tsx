import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { clsx } from 'clsx';
import { useAuth } from '../context/AuthContext';
import { Logo } from '../components/Logo';
import { BalanceLine } from '../components/BalanceLine';
import { PresetSwitch } from '../components/PresetSwitch';
import { PRESETS, Scores, VERDICTS, points, DIMENSIONS } from '../domain/verdict';
import { GoalType } from '../types';

// An illustration for the sign-in screen. Real verdicts come from the server.
const EXAMPLE_IDEA =
  'A checker that warns backend engineers about slow PostgreSQL queries during code review, before the queries reach production.';
const EXAMPLE_SCORES: Scores = {
  demand_pain: 3.5,
  competition: 2.5,
  feasibility: 4,
  risk: 3,
  differentiation: 3,
  learning: 4.5,
};

export const AuthPage: React.FC = () => {
  const [isRegister, setIsRegister] = useState(false);
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [goal, setGoal] = useState<GoalType>('startup');

  const { login, register } = useAuth();
  const navigate = useNavigate();

  const preset = PRESETS[goal];
  const total = DIMENSIONS.reduce((sum, d) => sum + points(EXAMPLE_SCORES[d.key], preset.weights[d.key]), 0);
  const style = VERDICTS[total >= preset.tGo ? 'GO' : total >= preset.tNo ? 'PIVOT' : 'NO-GO'];

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setIsLoading(true);
    try {
      if (isRegister) {
        await register(email, password);
        navigate('/profile');
      } else {
        await login(email, password);
        navigate('/dashboard');
      }
    } catch (err: any) {
      setError(err.message || 'Sign in failed. Try again.');
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="grid min-h-screen lg:grid-cols-[1.25fr_1fr]">
      {/* On small screens the form comes first. */}
      <section className="order-last flex flex-col gap-8 bg-brand p-6 text-white sm:p-10 lg:order-first">
        <Logo light />
        <div className="my-auto space-y-8">
          <div>
            <h1 className="max-w-xl font-display text-4xl font-extrabold leading-[0.98] tracking-tight sm:text-6xl">
              Find out if your idea holds up before you build it.
            </h1>
            <p className="mt-5 max-w-md text-lg leading-relaxed text-white/85">
              Six scores, weighed against what you are building for, ending in a clear go, pivot or no-go.
            </p>
          </div>

          <figure className="max-w-2xl rounded-2xl bg-sheet p-5 text-ink sm:p-6">
            <figcaption className="mb-4">
              <p className="text-sm text-muted">Example idea</p>
              <p className="mt-1 font-medium leading-snug">{EXAMPLE_IDEA}</p>
            </figcaption>
            <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
              <PresetSwitch value={goal} onChange={setGoal} label="Try a goal on the example" />
              <p className={clsx('rounded-full px-4 py-1 font-display text-2xl font-extrabold tabular-nums', style.soft, style.text)} aria-live="polite">
                {style.word} {total.toFixed(1)}
              </p>
            </div>
            <BalanceLine scores={EXAMPLE_SCORES} weights={preset.weights} tGo={preset.tGo} tNo={preset.tNo} />
          </figure>
        </div>
      </section>

      <section className="flex items-center justify-center bg-sheet p-6 py-14 sm:p-12">
        <div className="w-full max-w-sm">
          <div className="mb-10 lg:hidden">
            <Logo />
          </div>
          <h2 className="text-2xl font-semibold tracking-tight">{isRegister ? 'Create your account' : 'Sign in'}</h2>
          <p className="mt-2 text-muted">
            {isRegister ? 'Next, tell us about your team so scores fit you.' : 'Pick up where you left off.'}
          </p>

          <form onSubmit={handleSubmit} className="mt-8 space-y-4">
            {error && (
              <p role="alert" className="notice-error">
                {error}
              </p>
            )}
            <label className="block">
              <span className="label">Email</span>
              <input type="email" required autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="you@example.com" className="field h-10" />
            </label>
            <label className="block">
              <span className="label">Password</span>
              <input
                type="password"
                required
                minLength={6}
                autoComplete={isRegister ? 'new-password' : 'current-password'}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder={isRegister ? 'At least 6 characters' : ''}
                className="field h-10"
              />
            </label>
            <button type="submit" disabled={isLoading} className="btn-primary h-10 w-full">
              {isLoading ? 'One moment' : isRegister ? 'Create account' : 'Sign in'}
            </button>
          </form>

          <p className="mt-6 text-sm text-muted">
            {isRegister ? 'Already have an account?' : 'New here?'}{' '}
            <button
              type="button"
              onClick={() => {
                setIsRegister(!isRegister);
                setError(null);
              }}
              className="link"
            >
              {isRegister ? 'Sign in instead' : 'Create an account'}
            </button>
          </p>
        </div>
      </section>
    </div>
  );
};
