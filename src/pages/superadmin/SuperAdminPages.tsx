import React from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '@/api/client';
import { Badge, Button, Card, CardContent, CardHeader, Select } from '@/components/ui/primitives';
import { formatDate } from '@/lib/utils';

export function PlatformSchoolsPage() {
  const qc = useQueryClient();
  const { data: schools = [] } = useQuery({ queryKey: ['superadmin-schools'], queryFn: async () => (await api.get('/superadmin/schools')).data });

  const statusMut = useMutation({
    mutationFn: ({ id, status }: { id: string; status: string }) => api.put(`/superadmin/schools/${id}/status`, { status }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['superadmin-schools', 'superadmin-analytics'] }),
  });

  const planMut = useMutation({
    mutationFn: ({ id, plan_slug }: { id: string; plan_slug: string }) => api.put(`/superadmin/schools/${id}/plan`, { plan_slug }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['superadmin-schools', 'superadmin-analytics'] }),
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-extrabold text-slate-900">Platform Schools Directory</h1>
        <p className="text-xs text-slate-500">Approve registrations, suspend schools & assign SaaS plans</p>
      </div>
      <Card>
        <CardContent className="p-0 overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 text-slate-500 border-b border-slate-100">
              <tr>
                <th className="px-4 py-3">School</th>
                <th className="px-4 py-3">Location</th>
                <th className="px-4 py-3">Students / Teachers</th>
                <th className="px-4 py-3">Plan</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {schools.map((s: any) => (
                <tr key={s.id}>
                  <td className="px-4 py-3">
                    <p className="font-bold text-slate-900">{s.name}</p>
                    <p className="text-[11px] font-mono text-slate-500">{s.school_code} • {s.email}</p>
                  </td>
                  <td className="px-4 py-3">{s.city}, {s.country}</td>
                  <td className="px-4 py-3">{s.students_count} / {s.teachers_count}</td>
                  <td className="px-4 py-3">
                    <Select className="w-36 py-1 text-xs" value={s.plan_slug} onChange={(e) => planMut.mutate({ id: s.id, plan_slug: e.target.value })}>
                      <option value="free_trial">Free Trial</option>
                      <option value="basic">Basic</option>
                      <option value="professional">Professional</option>
                      <option value="enterprise">Enterprise</option>
                    </Select>
                  </td>
                  <td className="px-4 py-3">
                    <Badge tone={s.status === 'active' ? 'green' : s.status === 'suspended' ? 'red' : 'amber'}>{s.status}</Badge>
                  </td>
                  <td className="px-4 py-3 text-right space-x-1">
                    {s.status !== 'active' && (
                      <Button size="sm" onClick={() => statusMut.mutate({ id: s.id, status: 'active' })}>Approve / Activate</Button>
                    )}
                    {s.status !== 'suspended' && (
                      <Button size="sm" variant="danger" onClick={() => statusMut.mutate({ id: s.id, status: 'suspended' })}>Suspend</Button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </CardContent>
      </Card>
    </div>
  );
}

export function PlatformPlansPage() {
  const { data: plans = [] } = useQuery({ queryKey: ['superadmin-plans'], queryFn: async () => (await api.get('/superadmin/plans')).data });
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-extrabold text-slate-900">SaaS Subscription Plans</h1>
        <p className="text-xs text-slate-500">Configured tiers, student/teacher quotas & feature gates</p>
      </div>
      <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {plans.map((p: any) => (
          <Card key={p.id} className="p-5 space-y-2">
            <h3 className="text-base font-extrabold text-slate-900">{p.name}</h3>
            <p className="text-xl font-extrabold text-blue-700">${p.price_monthly}/mo</p>
            <p className="text-xs text-slate-500">{p.description}</p>
            <div className="pt-2 space-y-1 text-xs text-slate-700">
              <p>Max Students: <b>{p.max_students}</b></p>
              <p>Max Teachers: <b>{p.max_teachers}</b></p>
              <p>AI Enabled: <b>{p.ai_enabled ? 'Yes' : 'No'}</b></p>
              <p>Custom Domain: <b>{p.custom_domain_enabled ? 'Yes' : 'No'}</b></p>
            </div>
          </Card>
        ))}
      </div>
    </div>
  );
}

export function PlatformAuditPage() {
  const { data: logs = [] } = useQuery({ queryKey: ['superadmin-audit'], queryFn: async () => (await api.get('/superadmin/audit-logs')).data });
  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-extrabold text-slate-900">Platform Audit Logs</h1>
      <Card>
        <CardContent className="p-0 overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 text-slate-500 border-b border-slate-100">
              <tr><th className="px-4 py-3">Date</th><th className="px-4 py-3">Action</th><th className="px-4 py-3">Resource</th><th className="px-4 py-3">School ID</th></tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {logs.map((l: any) => (
                <tr key={l.id}>
                  <td className="px-4 py-2.5">{formatDate(l.created_at)}</td>
                  <td className="px-4 py-2.5 font-mono font-semibold">{l.action}</td>
                  <td className="px-4 py-2.5">{l.resource_type}</td>
                  <td className="px-4 py-2.5 font-mono text-slate-400">{l.school_id || 'platform'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </CardContent>
      </Card>
    </div>
  );
}
