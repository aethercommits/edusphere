import React, { useEffect, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { CheckCircle2, ShieldCheck } from 'lucide-react';
import { api } from '@/api/client';
import { Button, Card, Input } from '@/components/ui/primitives';

export function VerifySchoolPage() {
  const [params] = useSearchParams();
  const token = params.get('token') || '';
  const [status, setStatus] = useState<'verifying' | 'done' | 'error'>('verifying');
  const [msg, setMsg] = useState('');

  useEffect(() => {
    if (!token) {
      setStatus('error');
      setMsg('Missing verification token.');
      return;
    }
    api
      .post('/auth/verify-school', { token })
      .then((r) => {
        setStatus('done');
        setMsg(`Activated! Official Admin login: ${r.data.official_admin_email}`);
      })
      .catch((err) => {
        setStatus('error');
        setMsg(err.response?.data?.detail || 'Verification failed.');
      });
  }, [token]);

  return (
    <div className="min-h-screen flex items-center justify-center bg-[#f4f7fb] p-4">
      <Card className="max-w-md w-full p-7 text-center space-y-4">
        <img src="/logo-icon.png" alt="EduCorner" className="h-12 w-12 mx-auto object-contain" />
        {status === 'verifying' && <p className="text-sm font-medium text-slate-600">Verifying school workspace...</p>}
        {status === 'done' && (
          <>
            <CheckCircle2 className="h-10 w-10 text-emerald-600 mx-auto" />
            <h2 className="text-xl font-bold text-slate-900">School Activated</h2>
            <p className="text-xs text-slate-600">{msg}</p>
            <Link to="/login">
              <Button className="w-full">Sign In Now</Button>
            </Link>
          </>
        )}
        {status === 'error' && (
          <>
            <h2 className="text-lg font-bold text-red-700">Verification Failed</h2>
            <p className="text-xs text-slate-600">{msg}</p>
            <Link to="/login">
              <Button variant="outline">Back to Login</Button>
            </Link>
          </>
        )}
      </Card>
    </div>
  );
}

export function ForgotPasswordPage() {
  const [params] = useSearchParams();
  const resetToken = params.get('token') || '';
  const navigate = useNavigate();
  const [email, setEmail] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');

  const handleRequest = async (e: React.FormEvent) => {
    e.preventDefault();
    setErr('');
    const { data } = await api.post('/auth/forgot-password', { email });
    setMsg(data.message);
  };

  const handleReset = async (e: React.FormEvent) => {
    e.preventDefault();
    setErr('');
    try {
      await api.post('/auth/reset-password', { token: resetToken, new_password: newPassword });
      navigate('/login');
    } catch (error: any) {
      setErr(error.response?.data?.detail || 'Reset failed.');
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-[#f4f7fb] p-4">
      <Card className="max-w-md w-full p-7 space-y-4">
        <div className="flex items-center gap-2.5">
          <img src="/logo-icon.png" alt="EduCorner" className="h-8 w-8 object-contain" />
          <h2 className="text-lg font-extrabold text-slate-900">
            {resetToken ? 'Set New Password' : 'Reset Password'}
          </h2>
        </div>
        {msg && <p className="rounded-xl bg-emerald-50 border border-emerald-200 p-3 text-xs text-emerald-800">{msg}</p>}
        {err && <p className="rounded-xl bg-red-50 border border-red-200 p-3 text-xs text-red-700">{err}</p>}
        {resetToken ? (
          <form onSubmit={handleReset} className="space-y-3">
            <Input type="password" minLength={8} required value={newPassword} onChange={(e) => setNewPassword(e.target.value)} placeholder="New password (min 8 chars)" />
            <Button type="submit" className="w-full">Update Password</Button>
          </form>
        ) : (
          <form onSubmit={handleRequest} className="space-y-3">
            <Input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} placeholder="Enter your official or personal email" />
            <Button type="submit" className="w-full">Send Reset Instructions</Button>
          </form>
        )}
        <Link to="/login" className="block text-center text-xs font-semibold text-blue-700 hover:underline">
          Back to Sign In
        </Link>
      </Card>
    </div>
  );
}

export function SetupPage() {
  const navigate = useNavigate();
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [err, setErr] = useState('');

  const handleInit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErr('');
    try {
      await api.post('/auth/bootstrap-superadmin', { full_name: fullName, email, password });
      navigate('/login');
    } catch (error: any) {
      setErr(error.response?.data?.detail || 'Initialization failed');
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-[#f4f7fb] p-4">
      <Card className="max-w-md w-full p-7 space-y-4">
        <div className="flex items-center gap-3">
          <div className="h-10 w-10 rounded-xl bg-emerald-50 text-emerald-700 flex items-center justify-center">
            <ShieldCheck className="h-5 w-5" />
          </div>
          <div>
            <h2 className="text-lg font-extrabold text-slate-900">Initialize Platform Super Admin</h2>
            <p className="text-xs text-slate-500">One-time root setup for a fresh EduCorner deployment</p>
          </div>
        </div>
        {err && <p className="rounded-xl bg-red-50 border border-red-200 p-3 text-xs text-red-700">{err}</p>}
        <form onSubmit={handleInit} className="space-y-3">
          <Input required value={fullName} onChange={(e) => setFullName(e.target.value)} placeholder="Super Admin Full Name" />
          <Input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} placeholder="superadmin@educorner.app" />
          <Input type="password" minLength={8} required value={password} onChange={(e) => setPassword(e.target.value)} placeholder="Strong Password (min 8 chars)" />
          <Button type="submit" className="w-full">Create Super Admin</Button>
        </form>
        <Link to="/login" className="block text-center text-xs font-semibold text-blue-700 hover:underline">
          Back to Sign In
        </Link>
      </Card>
    </div>
  );
}
