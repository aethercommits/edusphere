import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { AlertTriangle, Bell, MessageSquare, Plus, Send } from 'lucide-react';
import { api } from '@/api/client';
import { useAuth } from '@/contexts/AuthContext';
import { Badge, Button, Card, CardContent, CardHeader, Input, Modal, Select, Textarea } from '@/components/ui/primitives';
import { formatDate } from '@/lib/utils';

export function NoticesAlertsPage() {
  const { user } = useAuth();
  const qc = useQueryClient();
  const canPost = ['school_admin', 'principal', 'vice_principal', 'teacher', 'receptionist'].includes(user?.role || '');
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({
    title: '',
    content: '',
    priority: 'normal',
    target_role: 'all',
    is_pinned: false,
    send_email: false,
    send_sms: false,
  });

  const { data: notices = [] } = useQuery({
    queryKey: ['notices'],
    queryFn: async () => (await api.get('/communication/notices')).data,
  });

  const postMut = useMutation({
    mutationFn: () => api.post('/communication/notices', form),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['notices'] });
      setOpen(false);
      setForm({ title: '', content: '', priority: 'normal', target_role: 'all', is_pinned: false, send_email: false, send_sms: false });
    },
  });

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-extrabold text-slate-900">Circulars & Emergency Alerts</h1>
          <p className="text-xs text-slate-500">School-wide notices, role-targeted announcements & real-time push alerts</p>
        </div>
        {canPost && (
          <Button onClick={() => setOpen(true)}><Plus className="h-4 w-4" /> Post Circular</Button>
        )}
      </div>

      <div className="space-y-3">
        {notices.length === 0 ? (
          <Card className="p-8 text-center text-sm text-slate-500">No circulars published yet.</Card>
        ) : (
          notices.map((n: any) => (
            <Card key={n.id} className={`p-5 ${n.priority === 'emergency' ? 'border-red-300 bg-red-50/40' : ''}`}>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  {n.priority === 'emergency' ? <AlertTriangle className="h-4 w-4 text-red-600" /> : <Bell className="h-4 w-4 text-blue-600" />}
                  <h3 className="text-base font-bold text-slate-900">{n.title}</h3>
                  <Badge tone={n.priority === 'emergency' ? 'red' : n.priority === 'important' ? 'amber' : 'slate'}>{n.priority}</Badge>
                  <Badge tone="blue">Target: {n.target_role}</Badge>
                </div>
                <span className="text-xs text-slate-400">{formatDate(n.created_at)} • {n.author_name}</span>
              </div>
              <p className="mt-2.5 text-sm text-slate-700 whitespace-pre-wrap">{n.content}</p>
            </Card>
          ))
        )}
      </div>

      <Modal open={open} onClose={() => setOpen(false)} title="Publish Circular / Alert">
        <form onSubmit={(e) => { e.preventDefault(); postMut.mutate(); }} className="space-y-3">
          <Input required placeholder="Circular Title" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} />
          <Textarea required rows={4} placeholder="Message content..." value={form.content} onChange={(e) => setForm({ ...form, content: e.target.value })} />
          <div className="grid grid-cols-2 gap-3">
            <Select value={form.priority} onChange={(e) => setForm({ ...form, priority: e.target.value })}>
              <option value="normal">Normal Circular</option>
              <option value="important">Important Notice</option>
              <option value="emergency">Emergency Alert</option>
            </Select>
            <Select value={form.target_role} onChange={(e) => setForm({ ...form, target_role: e.target.value })}>
              <option value="all">All School Users</option>
              <option value="student">Students Only</option>
              <option value="parent">Parents Only</option>
              <option value="teacher">Teachers Only</option>
            </Select>
          </div>
          <div className="flex flex-wrap gap-4 text-xs text-slate-700 pt-1">
            <label className="flex items-center gap-1.5"><input type="checkbox" checked={form.is_pinned} onChange={(e) => setForm({ ...form, is_pinned: e.target.checked })} /> Pin to top</label>
            <label className="flex items-center gap-1.5"><input type="checkbox" checked={form.send_email} onChange={(e) => setForm({ ...form, send_email: e.target.checked })} /> Dispatch Email</label>
            <label className="flex items-center gap-1.5"><input type="checkbox" checked={form.send_sms} onChange={(e) => setForm({ ...form, send_sms: e.target.checked })} /> SMS Hook</label>
          </div>
          <Button type="submit" className="w-full" disabled={postMut.isPending}>Publish Circular</Button>
        </form>
      </Modal>
    </div>
  );
}

export function MessagesPage() {
  const { user } = useAuth();
  const qc = useQueryClient();
  const [peerId, setPeerId] = useState('');
  const [body, setBody] = useState('');

  const { data: contacts = [] } = useQuery({
    queryKey: ['contacts'],
    queryFn: async () => (await api.get('/communication/contacts')).data,
  });

  const { data: messages = [] } = useQuery({
    queryKey: ['messages', peerId],
    queryFn: async () => (await api.get('/communication/messages', { params: { peer_id: peerId } })).data,
    enabled: Boolean(peerId),
    refetchInterval: 8000,
  });

  const sendMut = useMutation({
    mutationFn: () => api.post('/communication/messages', { recipient_id: peerId, body }),
    onSuccess: () => {
      setBody('');
      qc.invalidateQueries({ queryKey: ['messages', peerId] });
    },
  });

  const selectedPeer = contacts.find((c: any) => c.id === peerId);

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-2xl font-extrabold text-slate-900">Messages</h1>
        <p className="text-xs text-slate-500">Direct real-time chat between teachers, parents, students & administration</p>
      </div>

      <div className="grid md:grid-cols-3 gap-4 h-[620px]">
        <Card className="overflow-y-auto">
          <CardHeader><h2 className="text-sm font-bold text-slate-900">School Contacts</h2></CardHeader>
          <div className="divide-y divide-slate-100">
            {contacts.length === 0 ? (
              <p className="p-4 text-xs text-slate-500">No other users in this school yet.</p>
            ) : (
              contacts.map((c: any) => (
                <button
                  key={c.id}
                  onClick={() => setPeerId(c.id)}
                  className={`w-full text-left px-4 py-3 hover:bg-slate-50 transition ${peerId === c.id ? 'bg-blue-50/70' : ''}`}
                >
                  <p className="text-xs font-bold text-slate-900">{c.full_name}</p>
                  <p className="text-[11px] text-slate-500 capitalize">{c.role.replace('_', ' ')}</p>
                </button>
              ))
            )}
          </div>
        </Card>

        <Card className="md:col-span-2 flex flex-col overflow-hidden">
          {!peerId ? (
            <div className="flex-1 flex flex-col items-center justify-center text-slate-400 text-xs gap-2">
              <MessageSquare className="h-8 w-8" />
              <span>Select a contact to start messaging</span>
            </div>
          ) : (
            <>
              <CardHeader>
                <div>
                  <p className="text-sm font-bold text-slate-900">{selectedPeer?.full_name}</p>
                  <p className="text-[11px] text-slate-500 capitalize">{selectedPeer?.role.replace('_', ' ')}</p>
                </div>
              </CardHeader>
              <div className="flex-1 overflow-y-auto p-4 space-y-3 bg-slate-50/40">
                {messages.map((m: any) => {
                  const mine = m.sender_id === user?.id;
                  return (
                    <div key={m.id} className={`flex ${mine ? 'justify-end' : 'justify-start'}`}>
                      <div className={`max-w-[75%] rounded-2xl px-4 py-2.5 text-xs ${mine ? 'bg-[var(--brand-primary,#1D4ED8)] text-white' : 'bg-white border border-slate-200 text-slate-800'}`}>
                        <p>{m.body}</p>
                        <p className={`text-[10px] mt-1 ${mine ? 'text-blue-100' : 'text-slate-400'}`}>
                          {new Date(m.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                        </p>
                      </div>
                    </div>
                  );
                })}
              </div>
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  if (body.trim()) sendMut.mutate();
                }}
                className="p-3 border-t border-slate-100 flex gap-2 bg-white"
              >
                <Input value={body} onChange={(e) => setBody(e.target.value)} placeholder="Type a message..." />
                <Button type="submit" disabled={sendMut.isPending}><Send className="h-4 w-4" /></Button>
              </form>
            </>
          )}
        </Card>
      </div>
    </div>
  );
}
