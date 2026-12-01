import React, { useState, useEffect } from 'react';
import { useLocation } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { api } from '../services/api';
import { VerdictData, ToolCallLog, GoalType } from '../types';
import { VerdictCard } from '../components/VerdictCard';
import { LiveProgressPanel } from '../components/LiveProgressPanel';
import { ClarifyingQuestionModal } from '../components/ClarifyingQuestionModal';
import {
  CheckCircle2,
  Play,
  RotateCcw,
  Sparkles,
  HelpCircle,
  SlidersHorizontal,
  Flame,
} from 'lucide-react';

export const ValidatePage: React.FC = () => {
  const { profile } = useAuth();
  const location = useLocation();

  const [ideaText, setIdeaText] = useState('');
  const [preset, setPreset] = useState<GoalType>(profile?.goal || 'startup');
  const [isValidating, setIsValidating] = useState(false);
  const [runId, setRunId] = useState('');
  const [activeAgent, setActiveAgent] = useState('');
  const [toolCalls, setToolCalls] = useState<ToolCallLog[]>([]);
  const [currentCost, setCurrentCost] = useState(0.0);
  const [elapsedSeconds, setElapsedSeconds] = useState(0.0);
  const [verdict, setVerdict] = useState<VerdictData | null>(null);

  // Clarifying question state
  const [clarifyingQuestion, setClarifyingQuestion] = useState<{
    isOpen: boolean;
    question: string;
    context?: string;
  }>({
    isOpen: false,
    question: '',
  });

  // Preload text if passed from Discover page
  useEffect(() => {
    if (location.state?.prefilledText) {
      setIdeaText(location.state.prefilledText);
    }
  }, [location.state]);

  const handleStartValidation = () => {
    if (!ideaText.trim() || isValidating) return;

    setIsValidating(true);
    setVerdict(null);
    setToolCalls([]);
    setCurrentCost(0.001);
    setElapsedSeconds(0);
    const newRunId = `run_${Date.now().toString(36)}`;
    setRunId(newRunId);

    // Multi-agent workflow simulation with realistic tool calls and latency
    const steps: Array<{
      delay: number;
      agent: string;
      toolCall: ToolCallLog;
      costDelta: number;
      askClarification?: { question: string; context: string };
    }> = [
      {
        delay: 600,
        agent: 'Orchestrator',
        toolCall: {
          id: 't-1',
          agent: 'Orchestrator',
          tool: 'rubric_selector.load',
          args: 'rubrics/demand_pain.yaml',
          status: 'completed',
          durationMs: 85,
          timestamp: new Date().toLocaleTimeString(),
        },
        costDelta: 0.0012,
      },
      {
        delay: 1500,
        agent: 'Scout Agent',
        toolCall: {
          id: 't-2',
          agent: 'Scout Agent',
          tool: 'reddit_scout.search_threads',
          args: 'query="query optimization pain" subreddits=["PostgreSQL", "devops"]',
          status: 'completed',
          durationMs: 420,
          timestamp: new Date().toLocaleTimeString(),
        },
        costDelta: 0.0085,
      },
      {
        delay: 2600,
        agent: 'Analyst Agent',
        toolCall: {
          id: 't-3',
          agent: 'Analyst Agent',
          tool: 'vector_kb.similarity_search',
          args: 'collection="saas_pricing_benchmarks" k=5',
          status: 'completed',
          durationMs: 190,
          timestamp: new Date().toLocaleTimeString(),
        },
        costDelta: 0.0064,
        askClarification: {
          question: 'What is your proposed initial pricing strategy and deployment model?',
          context: 'The Scout found that enterprise users strongly prefer on-prem / VPC agents due to DB credential security concerns.',
        },
      },
      {
        delay: 4200,
        agent: 'Critic Agent',
        toolCall: {
          id: 't-4',
          agent: 'Critic Agent',
          tool: 'competitor_moat.stress_test',
          args: 'competitors=["pganalyze", "datadog_dbm"] switching_cost="high"',
          status: 'completed',
          durationMs: 510,
          timestamp: new Date().toLocaleTimeString(),
        },
        costDelta: 0.0125,
      },
      {
        delay: 5500,
        agent: 'Scorer Agent',
        toolCall: {
          id: 't-5',
          agent: 'Scorer Agent',
          tool: 'weights_evaluator.compute',
          args: `preset="${preset}"`,
          status: 'completed',
          durationMs: 110,
          timestamp: new Date().toLocaleTimeString(),
        },
        costDelta: 0.0042,
      },
      {
        delay: 6800,
        agent: 'Verdict Agent',
        toolCall: {
          id: 't-6',
          agent: 'Verdict Agent',
          tool: 'verdict_synthesizer.generate_report',
          args: 'rubrics=["demand_pain", "feasibility", "market_size"]',
          status: 'completed',
          durationMs: 780,
          timestamp: new Date().toLocaleTimeString(),
        },
        costDelta: 0.0118,
      },
    ];

    let timer = 0;
    const interval = setInterval(() => {
      timer += 0.2;
      setElapsedSeconds(Number(timer.toFixed(1)));
    }, 200);

    steps.forEach((step, idx) => {
      setTimeout(() => {
        setActiveAgent(step.agent);
        setToolCalls((prev) => [...prev, step.toolCall]);
        setCurrentCost((prev) => Number((prev + step.costDelta).toFixed(4)));

        if (step.askClarification && idx === 2) {
          setClarifyingQuestion({
            isOpen: true,
            question: step.askClarification.question,
            context: step.askClarification.context,
          });
        }

        // Final completion
        if (idx === steps.length - 1) {
          clearInterval(interval);
          setIsValidating(false);
          setActiveAgent('Verdict Complete');
          setVerdict({
            verdict: 'GO',
            score: 83.4,
            confidence: 0.89,
            stability: 'High Stability',
            dimensions: [
              {
                dimension: 'Demand & Pain Severity',
                score: 88,
                conf: 0.92,
                evidence: {
                  quotes: ['Query tuning takes 30% of sprint capacity', 'Unindexed joins caused severe prod latency spike'],
                },
              },
              {
                dimension: 'Market Size & Growth',
                score: 79,
                conf: 0.85,
                evidence: { sources: ['Gartner Cloud DB Report 2026', 'DB-Engines Postgres ranking #1'] },
              },
              {
                dimension: 'Technical Feasibility & Scope',
                score: 85,
                conf: 0.90,
                evidence: { sources: ['OpenTelemetry SQL AST parsers available', 'eBPF probes ready'] },
              },
              {
                dimension: 'Competition & Defensibility',
                score: 74,
                conf: 0.82,
                evidence: { sources: ['Incumbents are bloated APMs; self-hosted focused wedge is clear'] },
              },
              {
                dimension: 'Unit Economics & Monetization',
                score: 86,
                conf: 0.88,
                evidence: { quotes: ['Willing to pay $199/database instance/month if it prevents downtime'] },
              },
              {
                dimension: 'Novelty & Differentiation',
                score: 88,
                conf: 0.91,
                evidence: { sources: ['Real-time AST query interceptor without performance overhead'] },
              },
            ],
            whatWouldMakeItGo: [
              'Build a non-invasive CLI agent that can run in local CI/CD pipelines before code is merged.',
              'Provide read-only credentials integration to remove security friction for early beta customers.',
              'Focus initial go-to-market on Series A/B engineering teams using Supabase or AWS RDS Aurora.',
            ],
            keyRisks: [
              'High friction if customer must grant write permissions to database instances.',
              'Competitors like Datadog adding native agentic indexing recommendations.',
            ],
            citations: [
              {
                title: 'Postgres Slow Query Logs in Production',
                source: 'Reddit r/PostgreSQL',
                url: 'https://reddit.com/r/PostgreSQL',
                excerpt: 'Our junior devs constantly write unindexed joins and ORM queries that lock tables. We need an automated guardian.',
              },
              {
                title: 'Database Reliability Report',
                source: 'Database Trends 2026',
                excerpt: '68% of engineering teams report database query degradation as their primary cause of latency SLAs breaches.',
              },
            ],
          });
        }
      }, step.delay);
    });
  };

  const handleClarifyingAnswerSubmit = async (answer: string) => {
    try {
      await api.submitAnswer(runId, answer, clarifyingQuestion.question);
    } catch (err) {
      console.error('Answer submission error:', err);
    }
  };

  return (
    <div className="max-w-6xl mx-auto px-4 py-8">
      {/* Header */}
      <div className="mb-8">
        <h1 className="text-3xl font-extrabold text-white tracking-tight flex items-center gap-3">
          <CheckCircle2 className="w-8 h-8 text-emerald-400" />
          <span>Idea Validation Studio</span>
        </h1>
        <p className="text-slate-400 text-sm mt-1">
          Submit your product idea for autonomous multi-agent scouting, stress-testing, and rubric-driven verdict generation.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-8">
        {/* Left Column: Input and Preset */}
        <div className="lg:col-span-6 space-y-6">
          <div className="bg-slate-900 border border-slate-800 rounded-2xl p-6">
            {/* Preset Selector */}
            <div className="flex items-center justify-between mb-3">
              <label className="text-xs font-semibold uppercase tracking-wider text-slate-300 flex items-center gap-1.5">
                <SlidersHorizontal className="w-3.5 h-3.5 text-emerald-400" />
                <span>Validation Preset</span>
              </label>
              <span className="text-xs text-slate-500">config/weights.json</span>
            </div>

            <div className="grid grid-cols-3 gap-2 mb-5">
              {[
                { id: 'startup', label: 'Startup' },
                { id: 'portfolio', label: 'Portfolio' },
                { id: 'course_project', label: 'Academic' },
              ].map((p) => (
                <button
                  key={p.id}
                  type="button"
                  onClick={() => setPreset(p.id as GoalType)}
                  className={`py-2 text-xs font-bold rounded-xl border transition-all ${
                    preset === p.id
                      ? 'border-emerald-500 bg-emerald-500/10 text-emerald-400'
                      : 'border-slate-800 bg-slate-950/60 text-slate-400 hover:text-slate-200'
                  }`}
                >
                  {p.label}
                </button>
              ))}
            </div>

            {/* Idea Textarea */}
            <div className="mb-5">
              <label className="block text-xs font-semibold uppercase tracking-wider text-slate-300 mb-1.5">
                Product Idea & Problem Description
              </label>
              <textarea
                rows={7}
                required
                value={ideaText}
                onChange={(e) => setIdeaText(e.target.value)}
                placeholder="Describe your idea, target audience, core pain point, and proposed solution...
e.g. A real-time PostgreSQL query anti-pattern detector that warns engineers in CI/CD before queries hit production, saving DB incidents."
                className="w-full bg-slate-950 border border-slate-800 rounded-xl p-3.5 text-sm text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-emerald-500/50 resize-none font-mono"
              />
            </div>

            <div className="flex items-center justify-between gap-3">
              <button
                type="button"
                onClick={() => {
                  setIdeaText('');
                  setVerdict(null);
                  setToolCalls([]);
                }}
                className="px-3.5 py-2.5 rounded-xl border border-slate-800 hover:bg-slate-800 text-slate-400 hover:text-slate-200 text-xs font-semibold flex items-center gap-1.5 transition-colors"
              >
                <RotateCcw className="w-3.5 h-3.5" />
                <span>Reset</span>
              </button>

              <button
                type="button"
                disabled={isValidating || !ideaText.trim()}
                onClick={handleStartValidation}
                className="flex-1 py-3 rounded-xl bg-emerald-500 hover:bg-emerald-400 text-slate-950 font-bold text-sm shadow-xl shadow-emerald-500/20 disabled:opacity-50 flex items-center justify-center gap-2 transition-all"
              >
                {isValidating ? (
                  <>
                    <Sparkles className="w-4 h-4 animate-spin" />
                    <span>Agents Evaluating...</span>
                  </>
                ) : (
                  <>
                    <Play className="w-4 h-4" />
                    <span>Run Multi-Agent Validation</span>
                  </>
                )}
              </button>
            </div>
          </div>

          {/* Live Progress Panel */}
          <LiveProgressPanel
            isRunning={isValidating}
            activeAgent={activeAgent}
            toolCalls={toolCalls}
            currentCost={currentCost}
            elapsedSeconds={elapsedSeconds}
          />
        </div>

        {/* Right Column: Verdict Card */}
        <div className="lg:col-span-6 space-y-6">
          {verdict ? (
            <VerdictCard verdict={verdict} />
          ) : (
            <div className="h-full min-h-[420px] bg-slate-900/40 border border-slate-800/80 rounded-2xl p-8 flex flex-col items-center justify-center text-center">
              <div className="w-16 h-16 rounded-2xl bg-slate-900 border border-slate-800 flex items-center justify-center text-slate-600 mb-4">
                <Flame className="w-8 h-8 text-emerald-400/40" />
              </div>
              <h3 className="text-base font-bold text-slate-300 mb-1">Verdict Awaiting Evaluation</h3>
              <p className="text-xs text-slate-500 max-w-sm">
                Enter your idea description and click "Run Multi-Agent Validation" to synthesize the 6-dimension score, evidence citations, and GO recommendations.
              </p>
            </div>
          )}
        </div>
      </div>

      {/* Clarifying Question Modal */}
      <ClarifyingQuestionModal
        isOpen={clarifyingQuestion.isOpen}
        runId={runId}
        question={clarifyingQuestion.question}
        context={clarifyingQuestion.context}
        onSubmit={handleClarifyingAnswerSubmit}
        onClose={() => setClarifyingQuestion({ isOpen: false, question: '' })}
      />
    </div>
  );
};
