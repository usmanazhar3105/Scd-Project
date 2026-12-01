import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import {
  Compass,
  Search,
  Sparkles,
  ArrowRight,
  TrendingUp,
  Cpu,
  Target,
  CheckCircle,
  ExternalLink,
} from 'lucide-react';

interface DiscoveredIdea {
  id: string;
  title: string;
  niche: string;
  targetUser: string;
  painSummary: string;
  matchScore: number;
  demandSignal: string;
  recommendedStack: string[];
}

export const DiscoverPage: React.FC = () => {
  const { profile } = useAuth();
  const navigate = useNavigate();

  const [nicheInput, setNicheInput] = useState('');
  const [isSearching, setIsSearching] = useState(false);
  const [results, setResults] = useState<DiscoveredIdea[]>([]);

  const sampleDiscoveries: DiscoveredIdea[] = [
    {
      id: 'disc-1',
      title: 'Automated Post-Incident Postmortem & Runbook Synthesizer',
      niche: 'DevOps & Site Reliability Engineering',
      targetUser: 'Senior DevOps / SRE leads at Series B+ tech firms',
      painSummary: 'Writing postmortems takes 6-12 engineering hours per outage; incident context is scattered across Slack, Datadog, and PagerDuty.',
      matchScore: 94,
      demandSignal: 'High: 18 recurring Reddit r/devops threads, 4.8k monthly searches.',
      recommendedStack: ['Python', 'FastAPI', 'Slack API', 'Postgres'],
    },
    {
      id: 'disc-2',
      title: 'Synthetic Data Benchmark Harness for Multi-Agent Tool Calls',
      niche: 'AI Agent Evaluation & Testing',
      targetUser: 'AI platform engineers and LLM application founders',
      painSummary: 'Evaluating multi-step agent actions currently relies on flaky mock fixtures with zero coverage of corner-case API failures.',
      matchScore: 91,
      demandSignal: 'Surging: 42% QoQ growth in GitHub issues regarding agent drift.',
      recommendedStack: ['Python', 'PyTorch', 'Docker', 'FastAPI'],
    },
    {
      id: 'disc-3',
      title: 'PostgreSQL Real-Time Query Anti-Pattern Interceptor',
      niche: 'Database Performance Optimization',
      targetUser: 'Backend engineers and database administrators',
      painSummary: 'ORM-generated queries introduce N+1 and full table scans silently before reaching staging/production environments.',
      matchScore: 88,
      demandSignal: 'Consistent: #1 complaint in Postgres community discord.',
      recommendedStack: ['Postgres', 'Rust/Python', 'OpenTelemetry'],
    },
  ];

  const handleDiscover = (e: React.FormEvent) => {
    e.preventDefault();
    if (!nicheInput.trim()) return;

    setIsSearching(true);
    // Simulate multi-agent scout generation calibrated to user profile
    setTimeout(() => {
      setResults(sampleDiscoveries);
      setIsSearching(false);
    }, 1200);
  };

  const handleValidateNow = (idea: DiscoveredIdea) => {
    navigate('/validate', {
      state: {
        prefilledText: `${idea.title}\n\nTarget Customer: ${idea.targetUser}\nCore Problem: ${idea.painSummary}\nNiche: ${idea.niche}`,
      },
    });
  };

  return (
    <div className="max-w-6xl mx-auto px-4 py-8">
      {/* Header */}
      <div className="mb-8">
        <h1 className="text-3xl font-extrabold text-white tracking-tight flex items-center gap-3">
          <Compass className="w-8 h-8 text-emerald-400" />
          <span>Venture & Idea Discovery</span>
        </h1>
        <p className="text-slate-400 text-sm mt-1">
          Scout untapped market wedges tailored to your team's skills, available hours, and compute capabilities.
        </p>
      </div>

      {/* Profile summary banner */}
      <div className="bg-slate-900/80 border border-slate-800 rounded-2xl p-4 mb-8 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <div className="p-2 rounded-xl bg-emerald-500/10 border border-emerald-500/20 text-emerald-400">
            <Target className="w-5 h-5" />
          </div>
          <div>
            <div className="text-xs text-slate-400 uppercase font-semibold">Your Calibrated Profile</div>
            <div className="text-sm font-bold text-white flex items-center gap-2">
              <span>Goal: <span className="text-emerald-400 capitalize">{profile?.goal || 'Startup'}</span></span>
              <span>•</span>
              <span>Compute: <span className="text-sky-400 capitalize">{profile?.compute || 'Laptop'}</span></span>
              <span>•</span>
              <span>Bandwidth: <span className="text-amber-400">{profile?.hours_per_week || 20} hrs/wk</span></span>
            </div>
          </div>
        </div>

        <div className="flex flex-wrap gap-1.5 max-w-md">
          {profile?.skills && profile.skills.length > 0 ? (
            profile.skills.slice(0, 5).map((s) => (
              <span key={s} className="px-2 py-0.5 rounded-md bg-slate-950 border border-slate-800 text-xs text-slate-300">
                {s}
              </span>
            ))
          ) : (
            <span className="text-xs text-slate-500 italic">No skills configured in profile</span>
          )}
        </div>
      </div>

      {/* Discovery search form */}
      <div className="bg-slate-900 border border-slate-800 rounded-2xl p-6 mb-8">
        <form onSubmit={handleDiscover} className="space-y-4">
          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-slate-300 mb-1.5">
              Target Niche / Industry / Keyword
            </label>
            <div className="flex flex-col sm:flex-row gap-3">
              <div className="relative flex-1">
                <Search className="w-4 h-4 text-slate-500 absolute left-3.5 top-3.5" />
                <input
                  type="text"
                  required
                  value={nicheInput}
                  onChange={(e) => setNicheInput(e.target.value)}
                  placeholder="e.g. Developer tooling for PostgreSQL, AI agent evaluation, B2B compliance workflows"
                  className="w-full bg-slate-950 border border-slate-800 rounded-xl pl-10 pr-4 py-3 text-sm text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-emerald-500/50"
                />
              </div>
              <button
                type="submit"
                disabled={isSearching}
                className="px-6 py-3 rounded-xl bg-emerald-500 hover:bg-emerald-400 text-slate-950 font-bold text-sm flex items-center justify-center gap-2 shadow-lg shadow-emerald-500/20 disabled:opacity-50 transition-all shrink-0"
              >
                <Sparkles className="w-4 h-4" />
                <span>{isSearching ? 'Scouting Market Signals...' : 'Scout Opportunities'}</span>
              </button>
            </div>
          </div>
        </form>
      </div>

      {/* Results List */}
      <div>
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-lg font-bold text-white flex items-center gap-2">
            <TrendingUp className="w-5 h-5 text-emerald-400" />
            <span>Discovered Opportunities ({results.length})</span>
          </h2>
        </div>

        {results.length === 0 ? (
          <div className="bg-slate-900/40 border border-slate-800/80 rounded-2xl p-12 text-center text-slate-500">
            <Compass className="w-12 h-12 mx-auto mb-3 opacity-30 text-emerald-400" />
            <p className="text-base font-medium text-slate-400">Enter a target niche above to trigger scout agents.</p>
            <p className="text-xs text-slate-500 mt-1">Our scouts parse recurring pain points, forum sentiment, and willingness to pay.</p>
          </div>
        ) : (
          <div className="space-y-4">
            {results.map((idea) => (
              <div
                key={idea.id}
                className="bg-slate-900 border border-slate-800 hover:border-slate-700/80 rounded-2xl p-6 transition-all shadow-lg flex flex-col md:flex-row md:items-center justify-between gap-6"
              >
                <div className="space-y-3 flex-1">
                  <div className="flex items-center gap-2.5">
                    <span className="px-2.5 py-0.5 rounded-full text-xs font-bold bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
                      {idea.matchScore}% Profile Fit
                    </span>
                    <span className="text-xs font-medium text-slate-400">{idea.niche}</span>
                  </div>

                  <h3 className="text-lg font-bold text-white tracking-tight">{idea.title}</h3>

                  <div className="text-xs text-slate-300">
                    <span className="font-semibold text-slate-200">Target User:</span> {idea.targetUser}
                  </div>

                  <p className="text-sm text-slate-300">{idea.painSummary}</p>

                  <div className="p-2.5 rounded-lg bg-slate-950 border border-slate-800/80 text-xs text-emerald-300/90 font-medium">
                    <span className="text-slate-400 font-semibold">Signal:</span> {idea.demandSignal}
                  </div>

                  <div className="flex items-center gap-2 pt-1">
                    <span className="text-[11px] text-slate-400 uppercase font-semibold">Tech Match:</span>
                    {idea.recommendedStack.map((tech) => (
                      <span key={tech} className="px-2 py-0.5 rounded bg-slate-800 text-[11px] text-slate-300">
                        {tech}
                      </span>
                    ))}
                  </div>
                </div>

                <div className="shrink-0">
                  <button
                    onClick={() => handleValidateNow(idea)}
                    className="w-full md:w-auto px-5 py-2.5 rounded-xl bg-slate-800 hover:bg-emerald-500 hover:text-slate-950 text-white font-semibold text-sm border border-slate-700 hover:border-emerald-500 transition-all flex items-center justify-center gap-2 group"
                  >
                    <span>Validate This Idea</span>
                    <ArrowRight className="w-4 h-4 group-hover:translate-x-1 transition-transform" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};
