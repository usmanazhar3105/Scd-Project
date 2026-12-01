import React, { useState, useEffect } from 'react';
import { api } from '../services/api';
import { Idea, IdeaVersion } from '../types';
import {
  History,
  GitCompare,
  ArrowRight,
  TrendingUp,
  Clock,
  Layers,
  ChevronRight,
} from 'lucide-react';

interface ComparisonData {
  ideaA: { title: string; version: string; scores: Record<string, number> };
  ideaB: { title: string; version: string; scores: Record<string, number> };
}

export const HistoryPage: React.FC = () => {
  const [ideas, setIdeas] = useState<Idea[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [selectedIdeaA, setSelectedIdeaA] = useState<string>('sample-1');
  const [selectedIdeaB, setSelectedIdeaB] = useState<string>('sample-2');

  const dimensionKeys = [
    'Demand & Pain Severity',
    'Market Size & Growth',
    'Technical Feasibility',
    'Competition & Moat',
    'Unit Economics',
    'Novelty & Differentiation',
  ];

  // Mocked comparison presets for visualization
  const comparisonData: ComparisonData = {
    ideaA: {
      title: 'Postgres Query Anti-Pattern Interceptor (v2)',
      version: 'v2.0 (Refined self-host wedge)',
      scores: {
        'Demand & Pain Severity': 88,
        'Market Size & Growth': 79,
        'Technical Feasibility': 85,
        'Competition & Moat': 74,
        'Unit Economics': 86,
        'Novelty & Differentiation': 88,
      },
    },
    ideaB: {
      title: 'Postgres Query Anti-Pattern Interceptor (v1)',
      version: 'v1.0 (Initial cloud SaaS idea)',
      scores: {
        'Demand & Pain Severity': 72,
        'Market Size & Growth': 82,
        'Technical Feasibility': 68,
        'Competition & Moat': 58,
        'Unit Economics': 64,
        'Novelty & Differentiation': 71,
      },
    },
  };

  useEffect(() => {
    const fetchIdeas = async () => {
      try {
        const list = await api.getIdeas();
        setIdeas(list);
      } catch (err) {
        console.error('Error fetching user ideas:', err);
      } finally {
        setIsLoading(false);
      }
    };
    fetchIdeas();
  }, []);

  return (
    <div className="max-w-6xl mx-auto px-4 py-8">
      {/* Header */}
      <div className="mb-8">
        <h1 className="text-3xl font-extrabold text-white tracking-tight flex items-center gap-3">
          <History className="w-8 h-8 text-emerald-400" />
          <span>Idea History & 6-Dimension Comparison</span>
        </h1>
        <p className="text-slate-400 text-sm mt-1">
          Review historical validation versions and compare iterations side-by-side across all validation pillars.
        </p>
      </div>

      {/* Side-by-Side 6 Dimensions Comparison Card */}
      <div className="bg-slate-900 border border-slate-800 rounded-2xl p-6 shadow-xl mb-10">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-slate-800 pb-4 mb-6">
          <div className="flex items-center gap-2">
            <GitCompare className="w-5 h-5 text-emerald-400" />
            <h2 className="text-base font-bold text-white">Side-by-Side Dimension Comparison</h2>
          </div>
          <span className="text-xs px-2.5 py-1 rounded-full bg-slate-800 text-slate-300 font-medium">
            Comparing Version Delta
          </span>
        </div>

        {/* Head-to-Head Titles */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6 mb-6">
          <div className="p-4 rounded-xl bg-slate-950 border border-emerald-500/20">
            <div className="text-[11px] font-bold uppercase tracking-wider text-emerald-400 mb-1">Iteration A (Current)</div>
            <div className="font-bold text-white text-base">{comparisonData.ideaA.title}</div>
            <div className="text-xs text-slate-400 mt-1">{comparisonData.ideaA.version}</div>
          </div>

          <div className="p-4 rounded-xl bg-slate-950 border border-slate-800">
            <div className="text-[11px] font-bold uppercase tracking-wider text-slate-400 mb-1">Iteration B (Previous)</div>
            <div className="font-bold text-white text-base">{comparisonData.ideaB.title}</div>
            <div className="text-xs text-slate-400 mt-1">{comparisonData.ideaB.version}</div>
          </div>
        </div>

        {/* 6 Dimensions Head-to-Head Table */}
        <div className="space-y-4">
          {dimensionKeys.map((dim) => {
            const scoreA = comparisonData.ideaA.scores[dim] || 0;
            const scoreB = comparisonData.ideaB.scores[dim] || 0;
            const delta = scoreA - scoreB;

            return (
              <div key={dim} className="p-4 rounded-xl bg-slate-950/60 border border-slate-800/80">
                <div className="flex justify-between items-center mb-2">
                  <span className="text-sm font-semibold text-slate-200">{dim}</span>
                  <div className="flex items-center gap-2">
                    <span className={`text-xs font-bold px-2 py-0.5 rounded ${
                      delta > 0
                        ? 'bg-emerald-500/10 text-emerald-400 border border-emerald-500/20'
                        : delta < 0
                        ? 'bg-rose-500/10 text-rose-400 border border-rose-500/20'
                        : 'bg-slate-800 text-slate-400'
                    }`}>
                      {delta > 0 ? `+${delta}%` : `${delta}%`}
                    </span>
                  </div>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  {/* Score A Bar */}
                  <div>
                    <div className="flex justify-between text-xs text-slate-400 mb-1">
                      <span>Iteration A</span>
                      <span className="font-bold text-emerald-400">{scoreA}%</span>
                    </div>
                    <div className="w-full bg-slate-800 rounded-full h-2 overflow-hidden">
                      <div className="bg-emerald-500 h-full rounded-full transition-all duration-500" style={{ width: `${scoreA}%` }} />
                    </div>
                  </div>

                  {/* Score B Bar */}
                  <div>
                    <div className="flex justify-between text-xs text-slate-400 mb-1">
                      <span>Iteration B</span>
                      <span className="font-bold text-slate-300">{scoreB}%</span>
                    </div>
                    <div className="w-full bg-slate-800 rounded-full h-2 overflow-hidden">
                      <div className="bg-slate-600 h-full rounded-full transition-all duration-500" style={{ width: `${scoreB}%` }} />
                    </div>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Saved Ideas List */}
      <div className="bg-slate-900 border border-slate-800 rounded-2xl p-6">
        <h2 className="text-base font-bold text-white mb-4 flex items-center gap-2">
          <Layers className="w-5 h-5 text-emerald-400" />
          <span>Your Validated Ideas ({ideas.length > 0 ? ideas.length : '1 Sample Indexed'})</span>
        </h2>

        {ideas.length > 0 ? (
          <div className="divide-y divide-slate-800">
            {ideas.map((idea) => (
              <div key={idea.id} className="py-4 flex items-center justify-between">
                <div>
                  <h3 className="font-semibold text-white text-sm">{idea.title}</h3>
                  <div className="flex items-center gap-3 text-xs text-slate-400 mt-1">
                    <span>Source: {idea.source}</span>
                    <span>•</span>
                    <span>ID: {idea.id.slice(0, 8)}...</span>
                  </div>
                </div>
                <button className="flex items-center gap-1 text-xs text-emerald-400 hover:text-emerald-300 font-semibold">
                  <span>View Versions</span>
                  <ChevronRight className="w-4 h-4" />
                </button>
              </div>
            ))}
          </div>
        ) : (
          <div className="p-4 rounded-xl bg-slate-950 border border-slate-800 flex items-center justify-between">
            <div>
              <h3 className="font-semibold text-white text-sm">PostgreSQL Query Anti-Pattern Interceptor</h3>
              <div className="flex items-center gap-3 text-xs text-slate-400 mt-1">
                <span>Source: Own idea</span>
                <span>•</span>
                <span>2 Versions Evaluated</span>
              </div>
            </div>
            <span className="text-xs px-2.5 py-1 rounded bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 font-bold">
              VERDICT: GO
            </span>
          </div>
        )}
      </div>
    </div>
  );
};
