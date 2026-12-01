import { Profile, Idea, IdeaVersion, User } from '../types';

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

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
      const error = await res.json().catch(() => ({ detail: 'Registration failed' }));
      throw new Error(error.detail || 'Registration failed');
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
      const error = await res.json().catch(() => ({ detail: 'Login failed' }));
      throw new Error(error.detail || 'Login failed');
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
      const error = await res.json().catch(() => ({ detail: 'Failed to fetch profile' }));
      throw new Error(error.detail || 'Failed to fetch profile');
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
      const error = await res.json().catch(() => ({ detail: 'Failed to update profile' }));
      throw new Error(error.detail || 'Failed to update profile');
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
      const error = await res.json().catch(() => ({ detail: 'Failed to fetch ideas' }));
      throw new Error(error.detail || 'Failed to fetch ideas');
    }
    return res.json();
  }

  async getIdeaVersions(ideaId: string): Promise<IdeaVersion[]> {
    const res = await fetch(`${API_URL}/ideas/${ideaId}/versions`, {
      method: 'GET',
      headers: this.getHeaders(),
    });
    if (!res.ok) {
      const error = await res.json().catch(() => ({ detail: 'Failed to fetch versions' }));
      throw new Error(error.detail || 'Failed to fetch versions');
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
      const error = await res.json().catch(() => ({ detail: 'Failed to submit answer' }));
      throw new Error(error.detail || 'Failed to submit answer');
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
      const error = await res.json().catch(() => ({ detail: 'Failed to submit approval' }));
      throw new Error(error.detail || 'Failed to submit approval');
    }
    return res.json();
  }
}

export const api = new ApiClient();
