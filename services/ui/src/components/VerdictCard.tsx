import React, { useState } from 'react';
import { VerdictData } from '../types';
import {
  CheckCircle,
  AlertTriangle,
  XCircle,
  HelpCircle,
  ExternalLink,
  ChevronDown,
  ChevronUp,
  ShieldCheck,
  TrendingUp,
  ArrowRight,
} from 'lucide-react';

interface VerdictCardProps {
  verdict: VerdictData;
}

export const VerdictCard: React.FC<VerdictCardProps> = ({ verdict }) => {
  const [showEvidence, setShowEvidence] = useState(false);

  // Badge styling based on verdict type
  const getBadgeConfig = (v: string) => {
    switch (v) {
      case 'GO':
        return {
          bg: 'bg-emerald-500/10 border-emerald-500/30 text-emerald-400',
          dot: 'bg-emerald-400',
          icon: CheckCircle,
          label: 'GO — Strong Venture Potential',
          desc: 'High demand signals, strong economic viability, and manageable friction.',
        };
      case 'PIVOT':
        return {
          bg: 'bg-amber-500/10 border-amber-500/30 text-amber-400',
          dot: 'bg-amber-400',
          icon: AlertTriangle,
          label: 'PIVOT — Needs Strategic Adjustment',
          desc: 'Core demand exists but current scope, pricing, or wedge requires adjustments.',
        };
      case 'NO-GO':
        return {
          bg: 'bg-rose-500/10 border-rose-500/30 text-rose-400',
          dot: 'bg-rose-400',
          icon: XCircle,
          label: 'NO-GO — Low Feasibility or Weak Demand',
          desc: 'Severe headwinds: saturated market, low willingness to pay, or high execution risk.',
        };
      default:
        return {
          bg: 'bg-slate-500/10 border-slate-500/30 text-slate-400',
          dot: 'bg-slate-400',
          icon: HelpCircle,
          label: 'INSUFFICIENT EVIDENCE',
          desc: 'Signals were sparse or inconclusive. Run specialized scouts to gather deeper market data.',
        };
    }
  };

  const badge = getBadgeConfig(verdict.verdict);
  const VerdictIcon = badge.icon;

  const getScoreColor = (score: number) => {
    if (score >= 75) return 'text-emerald-400 bg-emerald-500';
    if (score >= 50) return 'text-amber-400 bg-amber-500';
    return 'text-rose-400 bg-rose-500';
  };

  return (
    <div className="bg-slate-900/90 border border-slate-800 rounded-2xl shadow-xl overflow-hidden backdrop-blur-sm">
      {/* Top Banner */}
      <div className={`p-6 border-b border-slate-800/80 flex flex-col md:flex-row md:items-center justify-between gap-4 ${badge.bg}`}>
        <div className="flex items-start gap-4">
          <div className="p-2.5 rounded-xl bg-slate-950/40 border border-white/10 shrink-0">
            <VerdictIcon className="w-8 h-8" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <span className="font-extrabold text-2xl tracking-wide uppercase">{verdict.verdict}</span>
              <span className="text-xs px-2.5 py-0.5 rounded-full font-semibold border bg-slate-950/60">
                Score: {verdict.score.toFixed(1)} / 100
              </span>
            </div>
            <p className="text-sm mt-1 opacity-90 max-w-xl">{badge.desc}</p>
          </div>
        </div>

        {/* Metrics Pill */}
        <div className="flex items-center gap-4 bg-slate-950/60 px-4 py-2.5 rounded-xl border border-white/10 shrink-0">
          <div>
            <div className="text-[11px] text-slate-400 uppercase tracking-wider font-semibold">Confidence</div>
            <div className="text-base font-bold text-white">{(verdict.confidence * 100).toFixed(0)}%</div>
          </div>
          <div className="h-8 w-px bg-slate-800" />
          <div>
            <div className="text-[11px] text-slate-400 uppercase tracking-wider font-semibold">Stability</div>
            <div className="text-xs font-semibold text-emerald-400 flex items-center gap-1">
              <ShieldCheck className="w-3.5 h-3.5" />
              <span>{verdict.stability}</span>
            </div>
          </div>
        </div>
      </div>

      <div className="p-6 space-y-8">
        {/* 6 Dimensions Progress Bars */}
        <div>
          <h3 className="text-sm font-semibold uppercase tracking-wider text-slate-400 flex items-center gap-2 mb-4">
            <TrendingUp className="w-4 h-4 text-emerald-400" />
            <span>6 Dimension Assessment</span>
          </h3>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {verdict.dimensions.map((dim, idx) => {
              const colorCls = getScoreColor(dim.score);
              return (
                <div key={idx} className="bg-slate-950/60 border border-slate-800/80 rounded-xl p-4">
                  <div className="flex justify-between items-center mb-1.5">
                    <span className="text-sm font-medium text-slate-200">{dim.dimension}</span>
                    <span className="text-sm font-bold text-slate-100">{dim.score.toFixed(0)}%</span>
                  </div>

                  {/* Progress bar */}
                  <div className="w-full bg-slate-800/80 rounded-full h-2.5 overflow-hidden">
                    <div
                      className={`h-full rounded-full transition-all duration-700 ease-out ${colorCls.split(' ')[1]}`}
                      style={{ width: `${Math.min(100, Math.max(5, dim.score))}%` }}
                    />
                  </div>

                  <div className="flex justify-between items-center mt-2 text-[11px] text-slate-400">
                    <span>Confidence: {(dim.conf * 100).toFixed(0)}%</span>
                    {dim.evidence?.quotes?.length ? (
                      <span className="text-emerald-400/90 font-medium">
                        {dim.evidence.quotes.length} citations
                      </span>
                    ) : null}
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        {/* "What would make this GO?" Section */}
        {verdict.whatWouldMakeItGo && verdict.whatWouldMakeItGo.length > 0 && (
          <div className="bg-gradient-to-r from-emerald-950/30 via-slate-900 to-slate-900 border border-emerald-500/20 rounded-xl p-5">
            <h4 className="text-emerald-400 font-bold text-sm uppercase tracking-wide flex items-center gap-2 mb-3">
              <ArrowRight className="w-4 h-4" />
              <span>What Would Make This a "GO"?</span>
            </h4>
            <ul className="space-y-2 text-sm text-slate-300">
              {verdict.whatWouldMakeItGo.map((item, i) => (
                <li key={i} className="flex items-start gap-2.5">
                  <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 mt-2 shrink-0" />
                  <span>{item}</span>
                </li>
              ))}
            </ul>
          </div>
        )}

        {/* Evidence & Citations Toggle */}
        <div className="border-t border-slate-800/80 pt-4">
          <button
            onClick={() => setShowEvidence(!showEvidence)}
            className="flex items-center justify-between w-full text-slate-400 hover:text-slate-200 text-sm font-medium py-1 transition-colors"
          >
            <span>Market Evidence & Citations ({verdict.citations?.length || 0})</span>
            {showEvidence ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
          </button>

          {showEvidence && (
            <div className="mt-3 space-y-3">
              {verdict.citations && verdict.citations.length > 0 ? (
                verdict.citations.map((cite, i) => (
                  <div key={i} className="p-3.5 bg-slate-950 rounded-xl border border-slate-800 text-xs">
                    <div className="flex items-center justify-between text-slate-400 mb-1">
                      <span className="font-semibold text-slate-300">{cite.title}</span>
                      <span className="px-2 py-0.5 rounded bg-slate-800 text-emerald-400">{cite.source}</span>
                    </div>
                    <p className="text-slate-300 italic mb-2">"{cite.excerpt}"</p>
                    {cite.url && (
                      <a
                        href={cite.url}
                        target="_blank"
                        rel="noreferrer"
                        className="text-emerald-400 hover:underline flex items-center gap-1 inline-flex"
                      >
                        <span>View Source</span>
                        <ExternalLink className="w-3 h-3" />
                      </a>
                    )}
                  </div>
                ))
              ) : (
                <div className="text-slate-500 text-xs italic p-2">
                  No explicit web URLs indexed for this version.
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
