import React, { useState } from 'react';
import { HelpCircle, Send, X } from 'lucide-react';

interface ClarifyingQuestionModalProps {
  isOpen: boolean;
  question: string;
  context?: string;
  runId: string;
  onSubmit: (answer: string) => Promise<void>;
  onClose: () => void;
}

export const ClarifyingQuestionModal: React.FC<ClarifyingQuestionModalProps> = ({
  isOpen,
  question,
  context,
  runId,
  onSubmit,
  onClose,
}) => {
  const [answer, setAnswer] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);

  if (!isOpen) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!answer.trim()) return;
    setIsSubmitting(true);
    try {
      await onSubmit(answer);
      setAnswer('');
      onClose();
    } catch (err) {
      console.error('Failed to submit clarifying answer:', err);
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/75 backdrop-blur-sm">
      <div className="bg-slate-900 border border-slate-700/80 rounded-2xl w-full max-w-lg shadow-2xl overflow-hidden animate-in fade-in zoom-in-95 duration-200">
        <div className="p-5 border-b border-slate-800 flex items-center justify-between bg-slate-950/60">
          <div className="flex items-center gap-2 text-amber-400">
            <HelpCircle className="w-5 h-5" />
            <h3 className="font-bold text-base text-white">Agent Clarification Required</h3>
          </div>
          <button
            onClick={onClose}
            className="text-slate-400 hover:text-slate-200 p-1 rounded-lg hover:bg-slate-800 transition-colors"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="p-6 space-y-4">
          <div className="bg-amber-500/10 border border-amber-500/20 rounded-xl p-4 text-sm text-slate-200">
            <div className="font-semibold text-amber-300 text-xs uppercase tracking-wider mb-1">
              Question for Run {runId}
            </div>
            <p className="font-medium text-white">{question}</p>
            {context && <p className="text-xs text-slate-400 mt-2 italic">{context}</p>}
          </div>

          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-slate-300 mb-1.5">
              Your Answer / Clarification
            </label>
            <textarea
              rows={4}
              required
              value={answer}
              onChange={(e) => setAnswer(e.target.value)}
              placeholder="e.g. We plan to charge $29/mo with self-serve onboarding, targeting engineering leads at 50-200 person tech companies."
              className="w-full bg-slate-950 border border-slate-800 rounded-xl p-3 text-sm text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-emerald-500/50 focus:border-emerald-500 transition-all resize-none"
            />
          </div>

          <div className="flex items-center justify-end gap-3 pt-2">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 rounded-xl text-sm font-medium text-slate-400 hover:text-white hover:bg-slate-800 transition-colors"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={isSubmitting || !answer.trim()}
              className="flex items-center gap-2 px-5 py-2 rounded-xl text-sm font-semibold bg-emerald-500 hover:bg-emerald-400 text-slate-950 disabled:opacity-50 disabled:cursor-not-allowed shadow-lg shadow-emerald-500/20 transition-all"
            >
              <Send className="w-4 h-4" />
              <span>{isSubmitting ? 'Submitting...' : 'Submit Answer'}</span>
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
