import { useEffect, useState } from 'react';
import { api } from '../services/api';
import { Run, RunEvent } from '../types';

const POLL_MS = 1500;

/** Follow one run: live events, and its state until it ends. */
export function useRun(runId: string | null) {
  const [run, setRun] = useState<Run | null>(null);
  const [events, setEvents] = useState<RunEvent[]>([]);
  const [error, setError] = useState('');
  const [tick, setTick] = useState(0);

  useEffect(() => {
    setRun(null);
    setEvents([]);
    setError('');
  }, [runId]);

  useEffect(() => {
    if (!runId) return;
    const abort = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    let stopped = false;

    setEvents([]); // the server sends the stored events again
    api.streamEvents(runId, (event) => setEvents((all) => [...all, event]), abort.signal).catch(() => {
      // The state is polled below, so a lost stream only loses detail.
    });

    const poll = async () => {
      try {
        const state = await api.getRun(runId);
        if (stopped) return;
        setRun(state);
        setError('');
        if (state.status !== 'completed' && state.status !== 'failed') timer = setTimeout(poll, POLL_MS);
      } catch (err) {
        if (!stopped) setError((err as Error).message);
      }
    };
    poll();

    return () => {
      stopped = true;
      clearTimeout(timer);
      abort.abort();
    };
  }, [runId, tick]);

  return { run, events, error, refresh: () => setTick((t) => t + 1) };
}
