import React, { useEffect, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { CheckCircle2, Palette, ShieldCheck, Sparkles } from 'lucide-react';
import { api } from '@/api/client';
import { useAuth } from '@/contexts/AuthContext';
import { Badge, Button, Card, CardContent, CardHeader, Input, Select } from '@/components/ui/primitives';
import { formatDate } from '@/lib/utils';

export function SchoolSettingsPage() {
  const { refreshMe } = useAuth();
  const qc = useQueryClient();
  const [form, setForm] = useState({ name: '', primary_color: '#1D4ED8', secondary_color: '#4B7A3F', principal_name: '', academic_year: '', website: '', address: '', mobile: '' });
  const [logoFile, setLogoFile] = useState<File | null>(null);
  const [savedMsg, setSavedMsg] = useState('');
  const [gateway, setGateway] = useState<'stripe' | 'razorpay'>('stripe');

  const { data: branding } = useQuery({ queryKey: ['branding'], queryFn: async () => (await api.get('/school/branding')).data });
  const { data: sub } = useQuery({ queryKey: ['subscription'], queryFn: async () => (await api.get('/fees/subscription')).data });
  const { data: auditLogs = [] } = useQuery({ queryKey: ['school-audit'], queryFn: async () => (await api.get('/school/audit-logs')).data });

  useEffect(() => {
    if (branding) {
      setForm({
        name: branding.name || '',
        primary_color: branding.primary_color || '#1D4ED8',
        secondary_color: branding.secondary_color || '#4B7A3F',
        principal_name: branding.principal_name || '',
        academic_year: branding.academic_year || '2026-2027',
        website: branding.website || '',
        address: branding.address || '',
        mobile: branding.mobile || '',
      });
    }
  }, [branding]);

  const updateBrandMut = useMutation({
    mutationFn: () => api.put('/school/branding', form),
    onSuccess: async () => {
      await refreshMe();
      qc.invalidateQueries({ queryKey: ['branding'] });
      setSavedMsg('School branding & settings updated.');
    },
  });

  const uploadLogoMut = useMutation({
    mutationFn: async () => {
      const fd = new FormData();
      if (logoFile) fd.append('file', logoFile);
      return (await api.post('/school/logo', fd)).data;
    },
    onSuccess: async () => {
      await refreshMe();
      qc.invalidateQueries({ queryKey: ['branding'] });
      setLogoFile(null);
      setSavedMsg('School logo updated.');
    },
  });

  const upgradeMut = useMutation({
    mutationFn: async (planSlug: string) => {
      const init = await api.post('/fees/subscription/checkout', { plan_slug: planSlug, billing_cycle: 'monthly', gateway });
      if (init.data.checkout_url) window.open(init.data.checkout_url, '_blank');
      return (await api.post('/fees/subscription/confirm', {
        plan_slug: planSlug,
        billing_cycle: 'monthly',
        gateway,
        session_or_order_id: init.data.session_id || init.data.order_id || '',
      })).data;
    },
    onSuccess: async (res) => {
      await refreshMe();
      qc.invalidateQueries({ queryKey: ['subscription'] });
      setSavedMsg(`Subscription updated to ${res.plan} (${res.receipt_number})`);
    },
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-extrabold text-slate-900">School Branding, Subscription & Audit Logs</h1>
        <p className="text-xs text-slate-500">Customize your school workspace theme, manage SaaS plan & inspect security logs</p>
      </div>

      {savedMsg && (
        <div className="rounded-xl bg-emerald-50 border border-emerald-200 px-4 py-3 text-xs font-semibold text-emerald-800 flex items-center gap-2">
          <CheckCircle2 className="h-4 w-4" /> {savedMsg}
        </div>
      )}

      <div className="grid lg:grid-cols-2 gap-6">
        <Card className="p-5 space-y-4">
          <h2 className="text-sm font-bold flex items-center gap-2"><Palette className="h-4 w-4 text-blue-600" /> White-Label School Branding</h2>
          <form onSubmit={(e) => { e.preventDefault(); updateBrandMut.mutate(); }} className="space-y-3">
            <Input required placeholder="School Name" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="text-xs font-semibold text-slate-600">Primary Color</label>
                <Input type="color" value={form.primary_color} onChange={(e) => setForm({ ...form, primary_color: e.target.value })} className="h-10 p-1" />
              </div>
              <div>
                <label className="text-xs font-semibold text-slate-600">Secondary Color</label>
                <Input type="color" value={form.secondary_color} onChange={(e) => setForm({ ...form, secondary_color: e.target.value })} className="h-10 p-1" />
              </div>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <Input placeholder="Principal Name" value={form.principal_name} onChange={(e) => setForm({ ...form, principal_name: e.target.value })} />
              <Input placeholder="Academic Year" value={form.academic_year} onChange={(e) => setForm({ ...form, academic_year: e.target.value })} />
            </div>
            <Input placeholder="Website" value={form.website} onChange={(e) => setForm({ ...form, website: e.target.value })} />
            <Button type="submit" disabled={updateBrandMut.isPending}>Save Branding</Button>
          </form>

          <div className="pt-4 border-t border-slate-100 space-y-2">
            <label className="text-xs font-semibold text-slate-700">Upload School Logo</label>
            <div className="flex gap-2">
              <Input type="file" accept="image/*" onChange={(e) => setLogoFile(e.target.files?.[0] || null)} />
              <Button variant="outline" disabled={!logoFile || uploadLogoMut.isPending} onClick={() => uploadLogoMut.mutate()}>Upload</Button>
            </div>
          </div>
        </Card>

        <Card className="p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-bold flex items-center gap-2"><Sparkles className="h-4 w-4 text-amber-600" /> SaaS Subscription Plan</h2>
            <Select className="w-36 py-1 text-xs" value={gateway} onChange={(e) => setGateway(e.target.value as any)}>
              <option value="stripe">Stripe</option>
              <option value="razorpay">Razorpay</option>
            </Select>
          </div>
          {sub && (
            <div className="space-y-3">
              <p className="text-xs text-slate-600">
                Active Usage: <b>{sub.usage.students}</b> students • <b>{sub.usage.teachers}</b> teachers
              </p>
              <div className="grid sm:grid-cols-2 gap-3">
                {sub.available_plans.map((p: any) => {
                  const isCurrent = sub.current_plan === p.slug;
                  return (
                    <div key={p.slug} className={`rounded-xl border p-3.5 text-xs space-y-2 ${isCurrent ? 'border-blue-600 bg-blue-50/50' : 'border-slate-200'}`}>
                      <div className="flex justify-between items-center">
                        <span className="font-bold text-slate-900">{p.name}</span>
                        {isCurrent && <Badge tone="blue">Current</Badge>}
                      </div>
                      <p className="font-extrabold text-blue-700">{p.price_monthly === 0 ? 'Free' : `$${p.price_monthly}/mo`}</p>
                      <p className="text-[11px] text-slate-500">Up to {p.max_students} students • {p.max_teachers} teachers</p>
                      {!isCurrent && (
                        <Button size="sm" className="w-full" onClick={() => upgradeMut.mutate(p.slug)} disabled={upgradeMut.isPending}>
                          Switch to {p.name}
                        </Button>
                      )}
                    </div>
                  );
                })}
              </div>
            </div>
          )}
        </Card>
      </div>

      <Card>
        <CardHeader><h2 className="text-sm font-bold flex items-center gap-2"><ShieldCheck className="h-4 w-4 text-emerald-600" /> Tenant Security Audit Logs</h2></CardHeader>
        <CardContent className="p-0 overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 text-slate-500 border-b border-slate-100">
              <tr>
                <th className="px-4 py-3">Timestamp</th>
                <th className="px-4 py-3">Actor</th>
                <th className="px-4 py-3">Action</th>
                <th className="px-4 py-3">Resource</th>
                <th className="px-4 py-3">IP</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {auditLogs.map((l: any) => (
                <tr key={l.id}>
                  <td className="px-4 py-2.5 text-slate-500">{formatDate(l.created_at)}</td>
                  <td className="px-4 py-2.5 font-bold">{l.actor}</td>
                  <td className="px-4 py-2.5 font-mono">{l.action}</td>
                  <td className="px-4 py-2.5">{l.resource_type}</td>
                  <td className="px-4 py-2.5 text-slate-400">{l.ip_address || '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </CardContent>
      </Card>
    </div>
  );
}
