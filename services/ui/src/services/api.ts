import { Comparison, Idea, IdeaVersion, Profile, Run, RunEvent, Verdict } from '../types';

declare global {
  interface Window {
    // Written when the container starts, so one image works everywhere.
    __APP_CONFIG__?: { apiUrl?: string };
  }
}

export const apiUrl = () =>
  window.__APP_CONFIG__?.apiUrl || import.meta.env.VITE_API_URL || 'http://localhost:8000';

// FastAPI sends validation errors as a list; show their messages, not [object Object].
async function failure(res: Response, fallback: string): Promise<Error> {
  const { detail } = await res.json().catch(() => ({ detail: undefined }));
  if (Array.isArray(detail)) return new Error(detail.map((d) => d.msg).join(', '));
  return new Error(typeof detail === 'string' ? detail : fallback);
}

type AuthResult = { access_token: string; token_type: string; user_id: string; email: string };

class ApiClient {
  private headers(): Record<string, string> {
    const headers: Record<string, string> = { 'Content-Type': 'application/json' };
    const token = localStorage.getItem('access_token');
    if (token) headers.Authorization = `Bearer ${token}`;
    return headers;
  }

  private async request<T>(method: string, path: string, fallback: string, body?: unknown): Promise<T> {
    const res = await fetch(`${apiUrl()}${path}`, {
      method,
      headers: this.headers(),
      body: body === undefined ? undefined : JSON.stringify(body),
    });
    if (!res.ok) throw await failure(res, fallback);
    return res.json();
  }

  private async signIn(path: string, fallback: string, email: string, password: string): Promise<AuthResult> {
    const data = await this.request<AuthResult>('POST', path, fallback, { email, password });
    localStorage.setItem('access_token', data.access_token);
    return data;
  }

  register(email: string, password: string) {
    return this.signIn('/auth/register', 'Registration failed', email, password);
  }

  login(email: string, password: string) {
    return this.signIn('/auth/login', 'Login failed', email, password);
  }

  logout() {
    localStorage.removeItem('access_token');
  }

  getToken(): string | null {
    return localStorage.getItem('access_token');
  }

  getProfile() {
    return this.request<Profile>('GET', '/profile', 'Failed to fetch profile');
  }

  updateProfile(profile: Partial<Profile>) {
    return this.request<Profile>('PUT', '/profile', 'Failed to update profile', profile);
  }

  getIdeas() {
    return this.request<Idea[]>('GET', '/ideas', 'Failed to fetch ideas');
  }

  getIdeaVersions(ideaId: string) {
    return this.request<IdeaVersion[]>('GET', `/ideas/${ideaId}/versions`, 'Failed to fetch versions');
  }

  validate(body: { idea_id?: string; title?: string; description?: string; niche?: string; refresh?: boolean }) {
    return this.request<{ run_id: string; idea_id: string; cache_hit: boolean }>(
      'POST', '/validate', 'Could not start the validation', body,
    );
  }

  discover(nicheWish: string) {
    return this.request<{ run_id: string }>('POST', '/discover', 'Could not start the search', {
      niche_wish: nicheWish || null,
    });
  }

  getRun(runId: string) {
    return this.request<Run>('GET', `/runs/${runId}`, 'Could not read the run');
  }

  /** Server-sent events over fetch, because EventSource cannot send the token. */
  async streamEvents(runId: string, onEvent: (event: RunEvent) => void, signal: AbortSignal) {
    const res = await fetch(`${apiUrl()}/runs/${runId}/events`, { headers: this.headers(), signal });
    if (!res.ok || !res.body) return;
    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = '';
    for (;;) {
      const { value, done } = await reader.read();
      if (done) return;
      buffer += decoder.decode(value, { stream: true });
      const parts = buffer.split('\n\n');
      buffer = parts.pop() ?? '';
      for (const part of parts) {
        if (part.startsWith('data: ')) onEvent(JSON.parse(part.slice(6)));
      }
    }
  }

  submitAnswer(runId: string, answer: string, question?: string) {
    return this.request('POST', `/runs/${runId}/answer`, 'Failed to submit answer', { answer, question });
  }

  approve(runId: string, approved: boolean) {
    return this.request('POST', `/runs/${runId}/approve`, 'Failed to send your decision', { approved });
  }

  challenge(ideaId: string, dimension: string) {
    return this.request<{ outcome: { upheld: boolean; objection: string; version: number } }>(
      'POST', `/ideas/${ideaId}/challenge`, 'Could not challenge the claim', { dimension },
    );
  }

  previewWhatIf(ideaId: string, changes: Record<string, number>) {
    return this.request<{ preview: Verdict }>('POST', `/ideas/${ideaId}/whatif`, 'Could not preview', { changes });
  }

  applyRevision(ideaId: string, revision: string) {
    return this.request<{ run_id: string; version: number }>(
      'POST', `/ideas/${ideaId}/whatif`, 'Could not apply the change', { revision },
    );
  }

  compare(ids: string[]) {
    const query = ids.map((id) => `ids=${encodeURIComponent(id)}`).join('&');
    return this.request<{ ideas: Comparison[] }>('GET', `/compare?${query}`, 'Could not compare');
  }
}

export const api = new ApiClient();
