import React, { createContext, useContext, useState, useEffect } from 'react';
import { api } from '../services/api';
import { User, Profile } from '../types';

interface AuthContextType {
  token: string | null;
  isAuthenticated: boolean;
  user: User | null;
  profile: Profile | null;
  isLoading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, password: string) => Promise<void>;
  logout: () => void;
  refreshProfile: () => Promise<void>;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [token, setToken] = useState<string | null>(() => api.getToken());
  const [user, setUser] = useState<User | null>(null);
  const [profile, setProfile] = useState<Profile | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(true);

  const refreshProfile = async () => {
    if (!api.getToken()) {
      setProfile(null);
      setUser(null);
      setIsLoading(false);
      return;
    }
    try {
      const prof = await api.getProfile();
      setProfile(prof);
      setUser({ id: prof.user_id, email: localStorage.getItem('user_email') || '' });
    } catch (err) {
      console.error('Error fetching profile on auth restore:', err);
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    if (token) {
      refreshProfile();
    } else {
      setIsLoading(false);
    }
  }, [token]);

  const login = async (email: string, password: string) => {
    const res = await api.login(email, password);
    setToken(res.access_token);
    localStorage.setItem('user_email', email);
    setUser({ id: res.user_id, email: res.email });
    await refreshProfile();
  };

  const register = async (email: string, password: string) => {
    const res = await api.register(email, password);
    setToken(res.access_token);
    localStorage.setItem('user_email', email);
    setUser({ id: res.user_id, email: res.email });
    await refreshProfile();
  };

  const logout = () => {
    api.logout();
    localStorage.removeItem('user_email');
    setToken(null);
    setUser(null);
    setProfile(null);
  };

  return (
    <AuthContext.Provider
      value={{
        token,
        isAuthenticated: !!token,
        user,
        profile,
        isLoading,
        login,
        register,
        logout,
        refreshProfile,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
};
