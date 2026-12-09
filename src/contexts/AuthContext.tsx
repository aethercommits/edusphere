import React, { createContext, useContext, useEffect, useState } from 'react';
import { api } from '@/api/client';

export interface SchoolSummary {
  id: string;
  school_code: string;
  name: string;
  logo_url: string;
  primary_color: string;
  secondary_color: string;
  academic_year: string;
  default_email_domain: string;
  custom_domain?: string | null;
  domain_verified: boolean;
  status: string;
  subscription_plan: string;
  ai_enabled: boolean;
  custom_domain_enabled: boolean;
}

export interface AuthUser {
  id: string;
  school_id: string | null;
  username: string;
  email: string;
  personal_email?: string | null;
  full_name: string;
  role: string;
  phone: string;
  avatar_url: string;
  is_active: boolean;
  school: SchoolSummary | null;
}

interface AuthContextValue {
  user: AuthUser | null;
  loading: boolean;
  activeChildId: string | null;
  setActiveChildId: (id: string | null) => void;
  loginWithSession: (accessToken: string, refreshToken: string, csrfToken: string, user: AuthUser) => void;
  refreshMe: () => Promise<void>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [loading, setLoading] = useState(true);
  const [activeChildId, setActiveChildId] = useState<string | null>(
    localStorage.getItem('educorner_active_child_id')
  );

  const applyBranding = (u: AuthUser | null) => {
    const primary = u?.school?.primary_color || '#1D4ED8';
    const secondary = u?.school?.secondary_color || '#4B7A3F';
    document.documentElement.style.setProperty('--brand-primary', primary);
    document.documentElement.style.setProperty('--brand-secondary', secondary);
  };

  const refreshMe = async () => {
    const token = localStorage.getItem('educorner_access_token');
    if (!token) {
      setUser(null);
      setLoading(false);
      return;
    }
    try {
      const { data } = await api.get('/auth/me');
      setUser(data);
      applyBranding(data);
    } catch {
      localStorage.removeItem('educorner_access_token');
      localStorage.removeItem('educorner_refresh_token');
      setUser(null);
      applyBranding(null);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    refreshMe();
  }, []);

  const loginWithSession = (accessToken: string, refreshToken: string, csrfToken: string, u: AuthUser) => {
    localStorage.setItem('educorner_access_token', accessToken);
    localStorage.setItem('educorner_refresh_token', refreshToken);
    if (csrfToken) localStorage.setItem('educorner_csrf_token', csrfToken);
    setUser(u);
    applyBranding(u);
  };

  const logout = () => {
    localStorage.removeItem('educorner_access_token');
    localStorage.removeItem('educorner_refresh_token');
    localStorage.removeItem('educorner_csrf_token');
    localStorage.removeItem('educorner_active_child_id');
    setUser(null);
    setActiveChildId(null);
    applyBranding(null);
  };

  const handleSetChild = (id: string | null) => {
    setActiveChildId(id);
    if (id) localStorage.setItem('educorner_active_child_id', id);
    else localStorage.removeItem('educorner_active_child_id');
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        loading,
        activeChildId,
        setActiveChildId: handleSetChild,
        loginWithSession,
        refreshMe,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}
