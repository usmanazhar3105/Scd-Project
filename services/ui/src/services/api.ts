import { Profile, Idea, IdeaVersion, User } from '../types';

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

// FastAPI sends validation errors as a list; show their messages, not [object Object].
async function failure(res: Response, fallback: string): Promise<Error> {
  const { detail } = await res.json().catch(() => ({ detail: undefined }));
  if (Array.isArray(detail)) return new Error(detail.map((d) => d.msg).join(', '));
  return new Error(typeof detail === 'string' ? detail : fallback);
}

class ApiClient {
  private getHeaders(): HeadersInit {
    const headers: HeadersInit = {
      'Content-Type': 'application/json',
    };
    const token = localStorage.getItem('access_token');
    if (token) {
      headers['Authorization'] = `Bearer ${token}`;
    }
    return headers;
  }

  // Auth
  async register(email: string, password: string): Promise<{ access_token: string; token_type: string; user_id: string; email: string }> {
    const res = await fetch(`${API_URL}/auth/register`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, password }),
    });
    if (!res.ok) {
      throw await failure(res, 'Registration failed');
    }
    const data = await res.json();
    localStorage.setItem('access_token', data.access_token);
    return data;
  }

  async login(email: string, password: string): Promise<{ access_token: string; token_type: string; user_id: string; email: string }> {
    const res = await fetch(`${API_URL}/auth/login`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, password }),
    });
    if (!res.ok) {
      throw await failure(res, 'Login failed');
    }
    const data = await res.json();
    localStorage.setItem('access_token', data.access_token);
    return data;
  }

  logout() {
    localStorage.removeItem('access_token');
  }

  getToken(): string | null {
    return localStorage.getItem('access_token');
  }

  // Profile
  async getProfile(): Promise<Profile> {
    const res = await fetch(`${API_URL}/profile`, {
      method: 'GET',
      headers: this.getHeaders(),
    });
    if (!res.ok) {
      throw await failure(res, 'Failed to fetch profile');
    }
    return res.json();
  }

  async updateProfile(profile: Partial<Profile>): Promise<Profile> {
    const res = await fetch(`${API_URL}/profile`, {
      method: 'PUT',
      headers: this.getHeaders(),
      body: JSON.stringify(profile),
    });
    if (!res.ok) {
      throw await failure(res, 'Failed to update profile');
    }
    return res.json();
  }

  // Ideas
  async getIdeas(): Promise<Idea[]> {
    const res = await fetch(`${API_URL}/ideas`, {
      method: 'GET',
      headers: this.getHeaders(),
    });
    if (!res.ok) {
      throw await failure(res, 'Failed to fetch ideas');
    }
    return res.json();
  }

  async getIdeaVersions(ideaId: string): Promise<IdeaVersion[]> {
    const res = await fetch(`${API_URL}/ideas/${ideaId}/versions`, {
      method: 'GET',
      headers: this.getHeaders(),
    });
    if (!res.ok) {
      throw await failure(res, 'Failed to fetch versions');
    }
    return res.json();
  }

  // Runs & Clarification
  async submitAnswer(runId: string, answer: string, question?: string): Promise<{ status: string; run_id: string; answer: string }> {
    const res = await fetch(`${API_URL}/runs/${runId}/answer`, {
      method: 'POST',
      headers: this.getHeaders(),
      body: JSON.stringify({ answer, question }),
    });
    if (!res.ok) {
      throw await failure(res, 'Failed to submit answer');
    }
    return res.json();
  }

  // Approvals
  async submitApproval(runId: string, action: string, decision: string): Promise<any> {
    const res = await fetch(`${API_URL}/approve`, {
      method: 'POST',
      headers: this.getHeaders(),
      body: JSON.stringify({ run_id: runId, action, decision }),
    });
    if (!res.ok) {
      throw await failure(res, 'Failed to submit approval');
    }
    return res.json();
  }
}

export const api = new ApiClient();
