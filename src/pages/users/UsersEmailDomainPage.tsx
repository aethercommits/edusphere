import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { CheckCircle2, Globe, KeyRound, Link2, Mail, Plus, Power, Upload } from 'lucide-react';
import { api } from '@/api/client';
import { Badge, Button, Card, CardContent, CardHeader, Input, Modal, Select } from '@/components/ui/primitives';

export function UsersEmailDomainPage() {
  const qc = useQueryClient();
  const [createOpen, setCreateOpen] = useState(false);
  const [bulkOpen, setBulkOpen] = useState(false);
  const [linkOpen, setLinkOpen] = useState(false);
  const [pwdUser, setPwdUser] = useState<any>(null);
  const [aliasUser, setAliasUser] = useState<any>(null);

  const [form, setForm] = useState({ username: '', full_name: '', role: 'student', password: '', personal_email: '', phone: '', class_id: '', id_number: '' });
  const [csvFile, setCsvFile] = useState<File | null>(null);
  const [bulkResult, setBulkResult] = useState<any>(null);
  const [newPwd, setNewPwd] = useState('');
  const [aliasesText, setAliasesText] = useState('');
  const [customDomain, setCustomDomain] = useState('');
  const [domainInfo, setDomainInfo] = useState<any>(null);
  const [linkForm, setLinkForm] = useState({ parent_user_id: '', student_id: '', relationship: 'Parent' });
  const [errMsg, setErrMsg] = useState('');

  const { data: users = [] } = useQuery({ queryKey: ['school-users'], queryFn: async () => (await api.get('/school/users')).data });
  const { data: classes = [] } = useQuery({ queryKey: ['classes'], queryFn: async () => (await api.get('/academic/classes')).data });
  const { data: branding } = useQuery({ queryKey: ['branding'], queryFn: async () => (await api.get('/school/branding')).data });

  const createMut = useMutation({
    mutationFn: async () => (await api.post('/school/users', form)).data,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['school-users'] });
      qc.invalidateQueries({ queryKey: ['students'] });
      setCreateOpen(false);
      setErrMsg('');
      setForm({ username: '', full_name: '', role: 'student', password: '', personal_email: '', phone: '', class_id: '', id_number: '' });
    },
    onError: (e: any) => setErrMsg(e.response?.data?.detail || 'Failed to create account'),
  });

  const bulkMut = useMutation({
    mutationFn: async () => {
      const fd = new FormData();
      if (csvFile) fd.append('file', csvFile);
      return (await api.post('/school/users/bulk-import', fd)).data;
    },
    onSuccess: (res) => {
      setBulkResult(res);
      qc.invalidateQueries({ queryKey: ['school-users'] });
    },
  });

  const toggleMut = useMutation({
    mutationFn: (id: string) => api.post(`/school/users/${id}/toggle-active`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['school-users'] }),
  });

  const resetPwdMut = useMutation({
    mutationFn: () => api.post(`/school/users/${pwdUser.id}/reset-password`, { new_password: newPwd }),
    onSuccess: () => { setPwdUser(null); setNewPwd(''); },
  });

  const aliasMut = useMutation({
    mutationFn: () => api.put(`/school/users/${aliasUser.id}/aliases`, { aliases: aliasesText.split(',').map((s) => s.trim()).filter(Boolean) }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['school-users'] }); setAliasUser(null); },
  });

  const linkMut = useMutation({
    mutationFn: () => api.post('/school/link-parent-student', linkForm),
    onSuccess: () => setLinkOpen(false),
  });

  const domainMut = useMutation({
    mutationFn: async () => (await api.post('/school/custom-domain', { custom_domain: customDomain })).data,
    onSuccess: (res) => { setDomainInfo(res); qc.invalidateQueries({ queryKey: ['branding'] }); },
    onError: (e: any) => setDomainInfo({ error: e.response?.data?.detail || 'Failed to configure domain' }),
  });

  const verifyDomainMut = useMutation({
    mutationFn: async () => (await api.post('/school/custom-domain/verify')).data,
    onSuccess: (res) => { setDomainInfo(res); qc.invalidateQueries({ queryKey: ['branding'] }); },
  });

  const parents = users.filter((u: any) => u.role === 'parent');
  const students = users.filter((u: any) => u.role === 'student' && u.student_id);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-extrabold text-slate-900">Users, School Emails & Custom Domain</h1>
          <p className="text-xs text-slate-500">
            Default school email domain: <b>@{branding?.default_email_domain}</b>
            {branding?.custom_domain && ` • Custom domain: ${branding.custom_domain} (${branding.domain_verified ? 'Verified' : 'Pending DNS'})`}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="outline" onClick={() => setLinkOpen(true)}><Link2 className="h-4 w-4" /> Link Parent-Student</Button>
          <Button variant="outline" onClick={() => setBulkOpen(true)}><Upload className="h-4 w-4" /> Bulk CSV Import</Button>
          <Button onClick={() => setCreateOpen(true)}><Plus className="h-4 w-4" /> Provision User & Email</Button>
        </div>
      </div>

      {/* Custom Domain Verification Card */}
      <Card className="p-5">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="h-10 w-10 rounded-xl bg-blue-50 text-blue-700 flex items-center justify-center"><Globe className="h-5 w-5" /></div>
            <div>
              <h2 className="text-sm font-bold text-slate-900">Custom School Domain & DNS Verification</h2>
              <p className="text-xs text-slate-500">Connect your school's domain (e.g. greenvalleyschool.edu) via live DNS TXT verification</p>
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Input className="w-64" value={customDomain} onChange={(e) => setCustomDomain(e.target.value)} placeholder={branding?.custom_domain || 'greenvalleyschool.edu'} />
            <Button variant="outline" onClick={() => domainMut.mutate()}>Save Domain</Button>
            {branding?.custom_domain && (
              <Button onClick={() => verifyDomainMut.mutate()} disabled={verifyDomainMut.isPending}>
                <CheckCircle2 className="h-4 w-4" /> Verify DNS TXT
              </Button>
            )}
          </div>
        </div>
        {branding?.custom_domain && !branding.domain_verified && (
          <div className="mt-3 rounded-xl bg-amber-50 border border-amber-200 p-3 text-xs text-amber-900">
            Add TXT record <code>_educorner.{branding.custom_domain}</code> with value{' '}
            <code>educorner-verify={branding.domain_verification_token}</code>, then click <b>Verify DNS TXT</b>.
          </div>
        )}
        {domainInfo && (
          <div className="mt-3 rounded-xl bg-slate-50 border border-slate-200 p-3 text-xs text-slate-700">
            {domainInfo.error || domainInfo.message}
          </div>
        )}
      </Card>

      {/* Users Table */}
      <Card>
        <CardHeader><h2 className="text-sm font-bold text-slate-900">School Accounts ({users.length})</h2></CardHeader>
        <CardContent className="p-0 overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 text-slate-500 border-b border-slate-100">
              <tr>
                <th className="px-4 py-3">Name & Role</th>
                <th className="px-4 py-3">Official School Email</th>
                <th className="px-4 py-3">Class / ID</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3 text-right">Account Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {users.map((u: any) => (
                <tr key={u.id}>
                  <td className="px-4 py-3">
                    <p className="font-bold text-slate-900">{u.full_name}</p>
                    <Badge tone="blue">{u.role.replace('_', ' ')}</Badge>
                  </td>
                  <td className="px-4 py-3">
                    <p className="font-mono text-slate-800">{u.email}</p>
                    {u.aliases?.length > 0 && <p className="text-[11px] text-slate-400">Aliases: {u.aliases.join(', ')}</p>}
                  </td>
                  <td className="px-4 py-3">{u.class_name || u.admission_number || u.employee_id || '—'}</td>
                  <td className="px-4 py-3">
                    <Badge tone={u.is_active ? 'green' : 'red'}>{u.is_active ? 'Active' : 'Disabled'}</Badge>
                  </td>
                  <td className="px-4 py-3 text-right space-x-1">
                    <Button size="sm" variant="outline" onClick={() => { setAliasUser(u); setAliasesText((u.aliases || []).join(', ')); }}>
                      <Mail className="h-3 w-3" /> Aliases
                    </Button>
                    <Button size="sm" variant="outline" onClick={() => setPwdUser(u)}>
                      <KeyRound className="h-3 w-3" /> Reset
                    </Button>
                    <Button size="sm" variant="outline" onClick={() => toggleMut.mutate(u.id)}>
                      <Power className="h-3 w-3" /> {u.is_active ? 'Disable' : 'Enable'}
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </CardContent>
      </Card>

      {/* Create User Modal */}
      <Modal open={createOpen} onClose={() => setCreateOpen(false)} title="Provision User & Official School Email">
        <form onSubmit={(e) => { e.preventDefault(); createMut.mutate(); }} className="space-y-3">
          {errMsg && <p className="text-xs text-red-700 bg-red-50 p-2.5 rounded-lg">{errMsg}</p>}
          <div className="grid grid-cols-2 gap-3">
            <Input required placeholder="Username (e.g. student001)" value={form.username} onChange={(e) => setForm({ ...form, username: e.target.value })} />
            <Select value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })}>
              <option value="student">Student</option>
              <option value="teacher">Teacher</option>
              <option value="parent">Parent</option>
              <option value="principal">Principal</option>
              <option value="vice_principal">Vice Principal</option>
              <option value="librarian">Librarian</option>
              <option value="accountant">Accountant</option>
              <option value="transport_manager">Transport Manager</option>
              <option value="receptionist">Receptionist</option>
              <option value="school_admin">School Admin</option>
            </Select>
          </div>
          <Input required placeholder="Full Name" value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} />
          <div className="grid grid-cols-2 gap-3">
            <Input placeholder="Personal Email (optional)" value={form.personal_email} onChange={(e) => setForm({ ...form, personal_email: e.target.value })} />
            <Input placeholder="Phone" value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} />
          </div>
          {form.role === 'student' && (
            <Select value={form.class_id} onChange={(e) => setForm({ ...form, class_id: e.target.value })}>
              <option value="">Assign Class (optional)</option>
              {classes.map((c: any) => <option key={c.id} value={c.id}>{c.name} {c.section}</option>)}
            </Select>
          )}
          <Input placeholder="Admission / Employee ID (auto if blank)" value={form.id_number} onChange={(e) => setForm({ ...form, id_number: e.target.value })} />
          <Input type="password" minLength={8} required placeholder="Initial Password (min 8 chars)" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} />
          <Button type="submit" className="w-full" disabled={createMut.isPending}>Create Account</Button>
        </form>
      </Modal>

      {/* Bulk CSV Modal */}
      <Modal open={bulkOpen} onClose={() => setBulkOpen(false)} title="Bulk CSV Import">
        <div className="space-y-3 text-xs">
          <p className="text-slate-600">Upload a CSV with headers: <code>username,full_name,role,personal_email,phone,class_name,id_number,password</code></p>
          <Input type="file" accept=".csv" onChange={(e) => setCsvFile(e.target.files?.[0] || null)} />
          <Button onClick={() => bulkMut.mutate()} disabled={!csvFile || bulkMut.isPending} className="w-full">Run Bulk Import</Button>
          {bulkResult && (
            <div className="rounded-xl bg-slate-50 border p-3 space-y-1">
              <p><b>Created:</b> {bulkResult.created_count} • <b>Errors:</b> {bulkResult.error_count}</p>
              {bulkResult.errors?.map((e: any, idx: number) => <p key={idx} className="text-red-600">Row {e.row}: {e.error}</p>)}
            </div>
          )}
        </div>
      </Modal>

      {/* Link Parent-Student Modal */}
      <Modal open={linkOpen} onClose={() => setLinkOpen(false)} title="Link Parent to Student">
        <form onSubmit={(e) => { e.preventDefault(); linkMut.mutate(); }} className="space-y-3">
          <Select required value={linkForm.parent_user_id} onChange={(e) => setLinkForm({ ...linkForm, parent_user_id: e.target.value })}>
            <option value="">Select Parent</option>
            {parents.map((p: any) => <option key={p.id} value={p.id}>{p.full_name} ({p.email})</option>)}
          </Select>
          <Select required value={linkForm.student_id} onChange={(e) => setLinkForm({ ...linkForm, student_id: e.target.value })}>
            <option value="">Select Student</option>
            {students.map((s: any) => <option key={s.student_id} value={s.student_id}>{s.full_name} ({s.admission_number})</option>)}
          </Select>
          <Button type="submit" className="w-full">Link Parent & Student</Button>
        </form>
      </Modal>

      <Modal open={Boolean(pwdUser)} onClose={() => setPwdUser(null)} title={`Reset Password: ${pwdUser?.email || ''}`}>
        <form onSubmit={(e) => { e.preventDefault(); resetPwdMut.mutate(); }} className="space-y-3">
          <Input type="password" minLength={8} required value={newPwd} onChange={(e) => setNewPwd(e.target.value)} placeholder="New temporary password" />
          <Button type="submit" className="w-full">Reset Password</Button>
        </form>
      </Modal>

      <Modal open={Boolean(aliasUser)} onClose={() => setAliasUser(null)} title={`Email Aliases: ${aliasUser?.email || ''}`}>
        <form onSubmit={(e) => { e.preventDefault(); aliasMut.mutate(); }} className="space-y-3">
          <Input value={aliasesText} onChange={(e) => setAliasesText(e.target.value)} placeholder="comma-separated aliases e.g. info@school.edu" />
          <Button type="submit" className="w-full">Save Aliases</Button>
        </form>
      </Modal>
    </div>
  );
}
