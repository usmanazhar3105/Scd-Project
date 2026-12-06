import React, { useEffect, useRef, useState } from 'react';

interface Props {
  question: string;
  onSubmit: (answer: string) => Promise<void>;
  onClose: () => void;
}

export const ClarifyingQuestionModal: React.FC<Props> = ({ question, onSubmit, onClose }) => {
  const ref = useRef<HTMLDialogElement>(null);
  const [answer, setAnswer] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    // Test environments have no showModal.
    if (ref.current && !ref.current.open) ref.current.showModal?.();
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError('');
    try {
      await onSubmit(answer.trim());
    } catch (err) {
      setError(`Could not save your answer: ${(err as Error).message}. Try again.`);
      setBusy(false);
    }
  };

  return (
    <dialog
      ref={ref}
      aria-labelledby="clarify-title"
      onCancel={(e) => {
        e.preventDefault();
        onClose();
      }}
      className="w-[min(34rem,calc(100vw-2rem))] rounded-xl bg-sheet p-6 text-ink sm:p-8"
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        <h2 id="clarify-title" className="text-lg font-semibold">
          {question}
        </h2>
        <label className="block">
          <span className="label">Your answer</span>
          <textarea autoFocus required rows={4} value={answer} onChange={(e) => setAnswer(e.target.value)} className="field resize-none" />
        </label>
        {error && (
          <p role="alert" className="notice-error">
            {error}
          </p>
        )}
        <div className="flex justify-end gap-2">
          <button type="button" onClick={onClose} className="btn-quiet">
            Answer later
          </button>
          <button type="submit" disabled={busy || !answer.trim()} className="btn-primary">
            {busy ? 'Sending answer' : 'Send answer'}
          </button>
        </div>
      </form>
    </dialog>
  );
};
