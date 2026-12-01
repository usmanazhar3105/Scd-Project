import React, { useEffect, useState } from 'react';
import { ToolCallLog } from '../types';
import { Activity, DollarSign, Clock, Cpu, CheckCircle2, Loader2, Terminal } from 'lucide-react';

interface LiveProgressPanelProps {
  isRunning: boolean;
  activeAgent: string;
  toolCalls: ToolCallLog[];
  currentCost: number;
  elapsedSeconds: number;
  tokensUsed?: number;
}

export const LiveProgressPanel: React.FC<LiveProgressPanelProps> = ({
  isRunning,
  activeAgent,
  toolCalls,
  currentCost,
  elapsedSeconds,
  tokensUsed = 1420,
}) => {
  return (
    <div className="bg-slate-950/80 border border-slate-800 rounded-2xl p-5 shadow-2xl backdrop-blur-md">
      {/* Header with status badges & cost */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800/80 pb-4 mb-4">
        <div className="flex items-center gap-3">
          <div className="relative">
            <div className="w-9 h-9 rounded-xl bg-slate-900 border border-slate-700/60 flex items-center justify-center">
              <Cpu className="w-5 h-5 text-emerald-400" />
            </div>
            {isRunning && (
              <span className="absolute -top-1 -right-1 flex h-3 w-3">
                <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75"></span>
                <span className="relative inline-flex rounded-full h-3 w-3 bg-emerald-500"></span>
              </span>
            )}
          </div>
          <div>
            <div className="text-xs text-slate-400 uppercase font-semibold tracking-wider">Active Agent</div>
            <div className="text-sm font-bold text-white flex items-center gap-2">
              <span>{activeAgent || (isRunning ? 'Initializing...' : 'Idle')}</span>
              {isRunning && <Loader2 className="w-3.5 h-3.5 animate-spin text-emerald-400" />}
            </div>
          </div>
        </div>

        {/* Telemetry counters */}
        <div className="flex items-center gap-3 sm:gap-4 bg-slate-900/90 px-3.5 py-1.5 rounded-xl border border-slate-800 text-xs">
          <div className="flex items-center gap-1.5 text-slate-300">
            <DollarSign className="w-3.5 h-3.5 text-emerald-400" />
            <span className="font-semibold text-white font-mono">${currentCost.toFixed(4)}</span>
          </div>
          <div className="w-px h-4 bg-slate-800" />
          <div className="flex items-center gap-1.5 text-slate-300">
            <Clock className="w-3.5 h-3.5 text-sky-400" />
            <span className="font-semibold text-white font-mono">{elapsedSeconds.toFixed(1)}s</span>
          </div>
          <div className="w-px h-4 bg-slate-800" />
          <div className="flex items-center gap-1.5 text-slate-300">
            <Activity className="w-3.5 h-3.5 text-violet-400" />
            <span className="font-semibold text-white font-mono">{tokensUsed} tok</span>
          </div>
        </div>
      </div>

      {/* Tool Calls Stream */}
      <div>
        <div className="text-xs font-semibold uppercase tracking-wider text-slate-400 flex items-center gap-2 mb-2.5">
          <Terminal className="w-3.5 h-3.5 text-slate-400" />
          <span>Real-time Tool Invocations</span>
        </div>

        <div className="space-y-2 max-h-56 overflow-y-auto pr-1">
          {toolCalls.length === 0 ? (
            <div className="text-xs text-slate-500 italic p-3 bg-slate-900/40 rounded-lg text-center border border-slate-900">
              {isRunning ? 'Listening for agent tool calls via SSE stream...' : 'No tool calls yet. Click "Validate" to start evaluation.'}
            </div>
          ) : (
            toolCalls.map((call) => (
              <div
                key={call.id}
                className="flex items-center justify-between gap-3 text-xs p-2.5 rounded-lg bg-slate-900/70 border border-slate-800/80 hover:border-slate-700 transition-colors"
              >
                <div className="flex items-center gap-2 min-w-0">
                  {call.status === 'running' ? (
                    <Loader2 className="w-3.5 h-3.5 animate-spin text-amber-400 shrink-0" />
                  ) : call.status === 'completed' ? (
                    <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400 shrink-0" />
                  ) : (
                    <span className="w-2 h-2 rounded-full bg-rose-500 shrink-0" />
                  )}
                  <span className="font-semibold text-slate-200 shrink-0">{call.agent}:</span>
                  <span className="font-mono text-emerald-300/90 truncate">{call.tool}</span>
                  {call.args && (
                    <span className="text-slate-500 font-mono text-[11px] truncate hidden md:inline">
                      ({call.args})
                    </span>
                  )}
                </div>

                <div className="flex items-center gap-2 shrink-0 text-[11px] text-slate-400 font-mono">
                  {call.durationMs && <span>{call.durationMs}ms</span>}
                  <span className="px-1.5 py-0.5 rounded bg-slate-800 text-slate-300 uppercase text-[10px]">
                    {call.status}
                  </span>
                </div>
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
};
