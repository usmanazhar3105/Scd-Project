import React, { useEffect, useRef, useState } from 'react';

interface Props {
  question: string;
  context?: string;
  onSubmit: (answer: string) => Promise<void>;
  onSkip: () => void;
}

export const ClarifyingQuestionModal: React.FC<Props> = ({ question, context, onSubmit, onSkip }) => {
  const ref = useRef<HTMLDialogElement>(null);
  const [answer, setAnswer] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (ref.current && !ref.current.open) ref.current.showModal();
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError('');
    try {
      await onSubmit(answer.trim());
    } catch (err) {
      setError(`Could not save your answer: ${(err as Error).message}. Try again or skip.`);
      setBusy(false);
    }
  };

  return (
    <dialog
      ref={ref}
      aria-labelledby="clarify-title"
      onCancel={(e) => {
        e.preventDefault();
        onSkip();
      }}
      className="w-[min(34rem,calc(100vw-2rem))] rounded-xl bg-sheet p-6 text-ink sm:p-8"
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        <h2 id="clarify-title" className="text-xl font-semibold">
          {question}
        </h2>
        {context && <p className="text-sm leading-relaxed text-muted">{context}</p>}
        <label className="block">
          <span className="label">Your answer</span>
          <textarea
            autoFocus
            required
            rows={4}
            value={answer}
            onChange={(e) => setAnswer(e.target.value)}
            placeholder="For example: $20 a month per team, running inside their own pipeline."
            className="field resize-none"
          />
        </label>
        {error && (
          <p role="alert" className="notice-error">
            {error}
          </p>
        )}
        <div className="flex justify-end gap-2">
          <button type="button" onClick={onSkip} className="btn-quiet">
            Skip question
          </button>
          <button type="submit" disabled={busy || !answer.trim()} className="btn-primary">
            {busy ? 'Sending answer' : 'Send answer'}
          </button>
        </div>
      </form>
    </dialog>
  );
};
