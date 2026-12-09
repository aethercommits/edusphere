import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { Building2, Eye, EyeOff, Lock, Mail, ShieldCheck, User } from 'lucide-react';
import { api } from '@/api/client';
import { useAuth } from '@/contexts/AuthContext';
import { Button, Card, Input } from '@/components/ui/primitives';

export function LoginPage() {
  const navigate = useNavigate();
  const { loginWithSession, user } = useAuth();
  const [mode, setMode] = useState<'email' | 'school_code'>('email');
  const [email, setEmail] = useState('');
  const [schoolCode, setSchoolCode] = useState('');
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [rememberMe, setRememberMe] = useState(true);
  const [showPwd, setShowPwd] = useState(false);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const [schoolBrand, setSchoolBrand] = useState<{ name: string; logo_url: string; primary_color: string } | null>(null);

  useEffect(() => {
    if (user) navigate('/dashboard', { replace: true });
  }, [user]);

  const { data: bootstrap } = useQuery({
    queryKey: ['bootstrap-status'],
    queryFn: async () => (await api.get('/auth/bootstrap-status')).data,
  });

  useEffect(() => {
    const code = schoolCode.trim().toLowerCase();
    if (code.length < 2) {
      setSchoolBrand(null);
      return;
    }
    const timer = setTimeout(async () => {
      try {
        const { data } = await api.get(`/auth/school-lookup/${encodeURIComponent(code)}`);
        setSchoolBrand(data);
      } catch {
        setSchoolBrand(null);
      }
    }, 350);
    return () => clearTimeout(timer);
  }, [schoolCode]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      const payload =
        mode === 'email'
          ? { email: email.trim(), password }
          : { school_code: schoolCode.trim(), username: username.trim(), password };
      const { data } = await api.post('/auth/login', payload);
      if (rememberMe && mode === 'email') {
        localStorage.setItem('educorner_remember_email', email.trim());
      }
      loginWithSession(data.access_token, data.refresh_token, data.csrf_token, data.user);
      navigate('/dashboard');
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Sign in failed. Please check your credentials.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    const saved = localStorage.getItem('educorner_remember_email');
    if (saved) setEmail(saved);
  }, []);

  return (
    <div className="min-h-screen grid lg:grid-cols-2 bg-[#f4f7fb]">
      {/* Left Hero Panel (Loop Learning Signature Clean Educational Artwork) */}
      <div className="hidden lg:flex flex-col justify-between bg-gradient-to-br from-[#0f294a] via-[#173b6c] to-[#1e4e8c] text-white p-12 relative overflow-hidden">
        <div className="flex items-center gap-3 z-10">
          <div className="h-11 w-11 rounded-2xl bg-white/95 p-1.5 flex items-center justify-center shadow-lg">
            <img src="/logo-icon.png" alt="EduCorner" className="h-8 w-8 object-contain" />
          </div>
          <div>
            <span className="text-xl font-extrabold tracking-tight">EduCorner</span>
            <p className="text-xs text-blue-200 font-medium">Loop Learning Multi-School Cloud</p>
          </div>
        </div>

        <div className="my-auto z-10 max-w-lg space-y-6">
          <div className="inline-flex items-center gap-2 rounded-full bg-white/10 border border-white/15 px-3.5 py-1.5 text-xs font-semibold text-emerald-200">
            <ShieldCheck className="h-4 w-4" /> Isolated Multi-Tenant Campus Workspaces
          </div>
          <h1 className="text-4xl font-extrabold leading-tight tracking-tight">
            Connect Teachers, Students, Parents & School Leaders.
          </h1>
          <p className="text-blue-100 text-base leading-relaxed">
            Manage digital assignments, Loop Points gamification, real-time attendance, report cards, school email domains, fees, and AI analytics — all inside your school's private workspace.
          </p>

          {/* Clean Educational Vector Illustration */}
          <div className="rounded-2xl bg-white/10 border border-white/15 p-6 backdrop-blur-xs">
            <svg viewBox="0 0 420 140" className="w-full h-32">
              <rect x="10" y="20" width="120" height="100" rx="14" fill="rgba(255,255,255,0.14)" />
              <circle cx="45" cy="52" r="14" fill="#6ee7b7" />
              <rect x="70" y="42" width="44" height="8" rx="4" fill="#ffffff" opacity="0.85" />
              <rect x="70" y="56" width="32" height="6" rx="3" fill="#ffffff" opacity="0.5" />
              <rect x="26" y="82" width="88" height="10" rx="5" fill="#93c5fd" opacity="0.7" />
              <rect x="26" y="98" width="60" height="8" rx="4" fill="#ffffff" opacity="0.4" />

              <rect x="150" y="10" width="120" height="118" rx="14" fill="rgba(255,255,255,0.2)" />
              <rect x="168" y="28" width="84" height="10" rx="5" fill="#fde68a" />
              <rect x="168" y="48" width="84" height="36" rx="8" fill="rgba(255,255,255,0.18)" />
              <path d="M180 74 L196 58 L212 66 L236 52" stroke="#6ee7b7" strokeWidth="3.5" fill="none" strokeLinecap="round" />
              <rect x="168" y="96" width="52" height="10" rx="5" fill="#ffffff" opacity="0.75" />

              <rect x="290" y="26" width="120" height="94" rx="14" fill="rgba(255,255,255,0.14)" />
              <circle cx="350" cy="58" r="18" fill="#93c5fd" opacity="0.9" />
              <path d="M342 58 L348 64 L360 52" stroke="#0f294a" strokeWidth="3" fill="none" strokeLinecap="round" />
              <rect x="312" y="88" width="76" height="8" rx="4" fill="#ffffff" opacity="0.8" />
              <rect x="324" y="102" width="52" height="6" rx="3" fill="#ffffff" opacity="0.45" />
            </svg>
          </div>
        </div>

        <div className="flex items-center justify-between text-xs text-blue-200/80 z-10">
          <span>EduCorner SaaS Platform</span>
          <span>Support: help@educorner.app</span>
        </div>
      </div>

      {/* Right Sign-In Card */}
      <div className="flex flex-col justify-center items-center p-6 sm:p-10">
        <div className="w-full max-w-md space-y-6">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2.5 lg:hidden">
              <img src="/logo-icon.png" alt="EduCorner" className="h-9 w-9 object-contain" />
              <span className="text-lg font-extrabold text-slate-900">EduCorner</span>
            </div>
            <Link to="/register-school" className="ml-auto text-xs font-bold text-blue-700 hover:underline">
              Register Your School →
            </Link>
          </div>

          <Card className="p-7 shadow-xl border-slate-200/90">
            <div className="flex items-center gap-3 mb-5">
              <img
                src={schoolBrand?.logo_url || '/logo-icon.png'}
                alt="School Icon"
                className="h-11 w-11 rounded-xl object-contain bg-slate-50 p-1.5 border border-slate-200"
              />
              <div>
                <h2 className="text-xl font-extrabold text-slate-900">
                  {schoolBrand ? schoolBrand.name : 'Sign in to EduCorner'}
                </h2>
                <p className="text-xs text-slate-500">
                  Enter your school credentials to access your portal
                </p>
              </div>
            </div>

            {/* Mode Switcher */}
            <div className="grid grid-cols-2 rounded-xl bg-slate-100 p-1 mb-5">
              <button
                type="button"
                onClick={() => setMode('email')}
                className={`rounded-lg py-2 text-xs font-bold transition ${
                  mode === 'email' ? 'bg-white text-slate-900 shadow-xs' : 'text-slate-500'
                }`}
              >
                Official Email
              </button>
              <button
                type="button"
                onClick={() => setMode('school_code')}
                className={`rounded-lg py-2 text-xs font-bold transition ${
                  mode === 'school_code' ? 'bg-white text-slate-900 shadow-xs' : 'text-slate-500'
                }`}
              >
                School Code + User
              </button>
            </div>

            {error && (
              <div className="mb-4 rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-xs font-medium text-red-700">
                {error}
              </div>
            )}

            <form onSubmit={handleSubmit} className="space-y-4">
              {mode === 'email' ? (
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1.5">School Email Address</label>
                  <div className="relative">
                    <Mail className="h-4 w-4 text-slate-400 absolute left-3.5 top-3" />
                    <Input
                      type="email"
                      required
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                      placeholder="student001@greenvalley.educorner.app"
                      className="pl-10"
                    />
                  </div>
                </div>
              ) : (
                <>
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1.5">School Code</label>
                    <div className="relative">
                      <Building2 className="h-4 w-4 text-slate-400 absolute left-3.5 top-3" />
                      <Input
                        required
                        value={schoolCode}
                        onChange={(e) => setSchoolCode(e.target.value)}
                        placeholder="e.g. greenvalley"
                        className="pl-10"
                      />
                    </div>
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1.5">Username</label>
                    <div className="relative">
                      <User className="h-4 w-4 text-slate-400 absolute left-3.5 top-3" />
                      <Input
                        required
                        value={username}
                        onChange={(e) => setUsername(e.target.value)}
                        placeholder="e.g. student001 or admin"
                        className="pl-10"
                      />
                    </div>
                  </div>
                </>
              )}

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1.5">Password</label>
                <div className="relative">
                  <Lock className="h-4 w-4 text-slate-400 absolute left-3.5 top-3" />
                  <Input
                    type={showPwd ? 'text' : 'password'}
                    required
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="Enter your password"
                    className="pl-10 pr-10"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPwd(!showPwd)}
                    className="absolute right-3 top-2.5 text-slate-400 hover:text-slate-600"
                  >
                    {showPwd ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                  </button>
                </div>
              </div>

              <div className="flex items-center justify-between text-xs">
                <label className="flex items-center gap-2 text-slate-600 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={rememberMe}
                    onChange={(e) => setRememberMe(e.target.checked)}
                    className="rounded border-slate-300"
                  />
                  Remember me
                </label>
                <Link to="/forgot-password" className="font-semibold text-blue-700 hover:underline">
                  Forgot password?
                </Link>
              </div>

              <Button type="submit" size="lg" className="w-full" disabled={loading}>
                {loading ? 'Signing in...' : 'Sign In'}
              </Button>
            </form>

            {(bootstrap?.oauth_google_enabled || bootstrap?.oauth_microsoft_enabled) && (
              <div className="mt-5 pt-5 border-t border-slate-100 space-y-2">
                <p className="text-[11px] text-center font-medium text-slate-400 uppercase tracking-wider">
                  Or continue with SSO
                </p>
                <div className="grid grid-cols-2 gap-2">
                  {bootstrap?.oauth_google_enabled && (
                    <Button variant="outline" type="button" size="sm" onClick={() => setError('Provide Google SSO ID token via configured OAuth flow.')}>
                      Google SSO
                    </Button>
                  )}
                  {bootstrap?.oauth_microsoft_enabled && (
                    <Button variant="outline" type="button" size="sm" onClick={() => setError('Provide Microsoft SSO token via configured OAuth flow.')}>
                      Microsoft SSO
                    </Button>
                  )}
                </div>
              </div>
            )}
          </Card>

          <div className="text-center space-y-2 text-xs text-slate-500">
            <p>
              New institution?{' '}
              <Link to="/register-school" className="font-bold text-blue-700 hover:underline">
                Create your isolated school workspace
              </Link>
            </p>
            {bootstrap && !bootstrap.initialized && (
              <p>
                First-time deployment?{' '}
                <Link to="/setup" className="font-bold text-emerald-700 hover:underline">
                  Initialize Platform Super Admin
                </Link>
              </p>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
