import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { BookOpen, Calendar, Download, Plus, Trash2 } from 'lucide-react';
import { api } from '@/api/client';
import { useAuth } from '@/contexts/AuthContext';
import { Badge, Button, Card, CardContent, CardHeader, Input, Modal, Select, Textarea } from '@/components/ui/primitives';
import { formatDate } from '@/lib/utils';

export function ResourcesPage() {
  const { user } = useAuth();
  const qc = useQueryClient();
  const canUpload = ['school_admin', 'principal', 'vice_principal', 'teacher'].includes(user?.role || '');
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({ title: '', class_id: '', subject_id: '', description: '', resource_type: 'pdf', external_url: '' });
  const [file, setFile] = useState<File | null>(null);

  const { data: materials = [] } = useQuery({
    queryKey: ['resources'],
    queryFn: async () => (await api.get('/academic/resources')).data,
  });
  const { data: classes = [] } = useQuery({
    queryKey: ['classes'],
    queryFn: async () => (await api.get('/academic/classes')).data,
    enabled: canUpload,
  });
  const { data: subjects = [] } = useQuery({
    queryKey: ['subjects', form.class_id],
    queryFn: async () => (await api.get('/academic/subjects', { params: form.class_id ? { class_id: form.class_id } : {} })).data,
    enabled: canUpload,
  });

  const uploadMut = useMutation({
    mutationFn: async () => {
      const fd = new FormData();
      Object.entries(form).forEach(([k, v]) => fd.append(k, v));
      if (file) fd.append('file', file);
      return (await api.post('/academic/resources', fd)).data;
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['resources'] });
      setOpen(false);
      setForm({ title: '', class_id: '', subject_id: '', description: '', resource_type: 'pdf', external_url: '' });
      setFile(null);
    },
  });

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-extrabold text-slate-900">Learning Resources Center</h1>
          <p className="text-xs text-slate-500">Study materials, lecture slides, guides & curated links uploaded by faculty</p>
        </div>
        {canUpload && (
          <Button onClick={() => setOpen(true)}><Plus className="h-4 w-4" /> Upload Material</Button>
        )}
      </div>

      <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
        {materials.length === 0 ? (
          <Card className="sm:col-span-3 p-8 text-center text-sm text-slate-500">No study materials published yet.</Card>
        ) : (
          materials.map((m: any) => (
            <Card key={m.id} className="p-5 flex flex-col justify-between">
              <div>
                <div className="flex items-center justify-between gap-2">
                  <Badge tone="blue">{m.resource_type.toUpperCase()}</Badge>
                  <span className="text-[11px] text-slate-400">{formatDate(m.created_at)}</span>
                </div>
                <h3 className="mt-3 text-base font-bold text-slate-900">{m.title}</h3>
                <p className="text-xs text-slate-500 mt-0.5">{m.class_name} • {m.subject_name}</p>
                {m.description && <p className="text-xs text-slate-600 mt-2">{m.description}</p>}
              </div>
              <div className="mt-4 pt-3 border-t border-slate-100 flex items-center justify-between">
                <span className="text-[11px] text-slate-500">By {m.uploaded_by}</span>
                {m.file_url ? (
                  <a href={m.file_url} target="_blank" rel="noreferrer">
                    <Button size="sm" variant="outline"><Download className="h-3.5 w-3.5" /> File</Button>
                  </a>
                ) : m.external_url ? (
                  <a href={m.external_url} target="_blank" rel="noreferrer">
                    <Button size="sm" variant="outline"><BookOpen className="h-3.5 w-3.5" /> Open Link</Button>
                  </a>
                ) : null}
              </div>
            </Card>
          ))
        )}
      </div>

      <Modal open={open} onClose={() => setOpen(false)} title="Upload Study Material">
        <form onSubmit={(e) => { e.preventDefault(); uploadMut.mutate(); }} className="space-y-3">
          <Input required placeholder="Resource Title" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} />
          <div className="grid grid-cols-2 gap-3">
            <Select required value={form.class_id} onChange={(e) => setForm({ ...form, class_id: e.target.value })}>
              <option value="">Select Class</option>
              {classes.map((c: any) => <option key={c.id} value={c.id}>{c.name} {c.section}</option>)}
            </Select>
            <Select value={form.subject_id} onChange={(e) => setForm({ ...form, subject_id: e.target.value })}>
              <option value="">General</option>
              {subjects.map((s: any) => <option key={s.id} value={s.id}>{s.name}</option>)}
            </Select>
          </div>
          <Select value={form.resource_type} onChange={(e) => setForm({ ...form, resource_type: e.target.value })}>
            <option value="pdf">PDF Document</option>
            <option value="slides">Presentation Slides</option>
            <option value="video">Video</option>
            <option value="link">External Link</option>
          </Select>
          <Textarea rows={2} placeholder="Description" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
          <Input placeholder="External URL (optional)" value={form.external_url} onChange={(e) => setForm({ ...form, external_url: e.target.value })} />
          <Input type="file" onChange={(e) => setFile(e.target.files?.[0] || null)} />
          <Button type="submit" className="w-full" disabled={uploadMut.isPending}>Publish Resource</Button>
        </form>
      </Modal>
    </div>
  );
}

export function AcademicSchedulePage() {
  const { user } = useAuth();
  const qc = useQueryClient();
  const isAdmin = ['school_admin', 'principal', 'vice_principal'].includes(user?.role || '');
  const canAddEvent = isAdmin || user?.role === 'teacher';

  const [tab, setTab] = useState<'timetable' | 'calendar' | 'classes'>('timetable');
  const [classForm, setClassForm] = useState({ name: '', section: 'A', grade_level: '1', room_number: '' });
  const [subjForm, setSubjForm] = useState({ class_id: '', name: '', code: '', teacher_id: '' });
  const [slotForm, setSlotForm] = useState({ class_id: '', subject_id: '', teacher_id: '', day_of_week: 'Monday', start_time: '09:00', end_time: '09:45', room: '' });
  const [eventForm, setEventForm] = useState({ title: '', description: '', event_type: 'event', start_date: '', end_date: '', location: '' });

  const { data: classes = [] } = useQuery({ queryKey: ['classes'], queryFn: async () => (await api.get('/academic/classes')).data });
  const { data: subjects = [] } = useQuery({ queryKey: ['subjects'], queryFn: async () => (await api.get('/academic/subjects')).data });
  const { data: timetable = [] } = useQuery({ queryKey: ['timetable'], queryFn: async () => (await api.get('/academic/timetable')).data });
  const { data: events = [] } = useQuery({ queryKey: ['calendar'], queryFn: async () => (await api.get('/academic/calendar')).data });
  const { data: teachers = [] } = useQuery({
    queryKey: ['teachers-list'],
    queryFn: async () => (await api.get('/school/users', { params: { role: 'teacher' } })).data,
    enabled: isAdmin,
  });

  const createClassMut = useMutation({
    mutationFn: () => api.post('/academic/classes', { ...classForm, grade_level: Number(classForm.grade_level) }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['classes'] }); setClassForm({ name: '', section: 'A', grade_level: '1', room_number: '' }); },
  });
  const createSubjMut = useMutation({
    mutationFn: () => api.post('/academic/subjects', { ...subjForm, teacher_id: subjForm.teacher_id || null }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['subjects'] }); setSubjForm({ class_id: '', name: '', code: '', teacher_id: '' }); },
  });
  const createSlotMut = useMutation({
    mutationFn: () => api.post('/academic/timetable', { ...slotForm, teacher_id: slotForm.teacher_id || null }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['timetable'] }); },
  });
  const delSlotMut = useMutation({
    mutationFn: (id: string) => api.delete(`/academic/timetable/${id}`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['timetable'] }),
  });
  const createEventMut = useMutation({
    mutationFn: () => api.post('/academic/calendar', eventForm),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['calendar'] }); setEventForm({ title: '', description: '', event_type: 'event', start_date: '', end_date: '', location: '' }); },
  });

  const days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-extrabold text-slate-900">Timetable, Calendar & Classes</h1>
          <p className="text-xs text-slate-500">Weekly schedule, campus events, classes & subject allocations</p>
        </div>
        <div className="inline-flex rounded-xl bg-white border border-slate-200 p-1">
          {([
            ['timetable', 'Weekly Timetable'],
            ['calendar', 'School Calendar'],
            ...(isAdmin ? [['classes', 'Classes & Subjects']] : []),
          ] as Array<[any, string]>).map(([k, lbl]) => (
            <button
              key={k}
              onClick={() => setTab(k)}
              className={`px-3 py-1.5 rounded-lg text-xs font-bold ${tab === k ? 'bg-[var(--brand-primary,#1D4ED8)] text-white' : 'text-slate-600'}`}
            >
              {lbl}
            </button>
          ))}
        </div>
      </div>

      {tab === 'timetable' && (
        <div className="space-y-6">
          {isAdmin && (
            <Card className="p-5">
              <h3 className="text-sm font-bold text-slate-900 mb-3">Add Timetable Period</h3>
              <form onSubmit={(e) => { e.preventDefault(); createSlotMut.mutate(); }} className="grid sm:grid-cols-4 gap-3">
                <Select required value={slotForm.class_id} onChange={(e) => setSlotForm({ ...slotForm, class_id: e.target.value })}>
                  <option value="">Class</option>
                  {classes.map((c: any) => <option key={c.id} value={c.id}>{c.name} {c.section}</option>)}
                </Select>
                <Select required value={slotForm.subject_id} onChange={(e) => setSlotForm({ ...slotForm, subject_id: e.target.value })}>
                  <option value="">Subject</option>
                  {subjects.filter((s: any) => !slotForm.class_id || s.class_id === slotForm.class_id).map((s: any) => (
                    <option key={s.id} value={s.id}>{s.name}</option>
                  ))}
                </Select>
                <Select value={slotForm.teacher_id} onChange={(e) => setSlotForm({ ...slotForm, teacher_id: e.target.value })}>
                  <option value="">Teacher (optional)</option>
                  {teachers.map((t: any) => <option key={t.id} value={t.id}>{t.full_name}</option>)}
                </Select>
                <Select value={slotForm.day_of_week} onChange={(e) => setSlotForm({ ...slotForm, day_of_week: e.target.value })}>
                  {days.map((d) => <option key={d} value={d}>{d}</option>)}
                </Select>
                <Input value={slotForm.start_time} onChange={(e) => setSlotForm({ ...slotForm, start_time: e.target.value })} placeholder="Start (09:00)" />
                <Input value={slotForm.end_time} onChange={(e) => setSlotForm({ ...slotForm, end_time: e.target.value })} placeholder="End (09:45)" />
                <Input value={slotForm.room} onChange={(e) => setSlotForm({ ...slotForm, room: e.target.value })} placeholder="Room" />
                <Button type="submit">Add Slot</Button>
              </form>
            </Card>
          )}

          <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-4">
            {days.map((day) => {
              const slots = timetable.filter((s: any) => s.day_of_week === day);
              return (
                <Card key={day}>
                  <CardHeader><h3 className="text-sm font-bold text-slate-900">{day}</h3></CardHeader>
                  <CardContent className="space-y-2.5">
                    {slots.length === 0 ? (
                      <p className="text-xs text-slate-400">No periods scheduled</p>
                    ) : (
                      slots.map((s: any) => (
                        <div key={s.id} className="rounded-xl bg-slate-50 border border-slate-100 p-3 flex items-center justify-between gap-2 text-xs">
                          <div>
                            <p className="font-bold text-slate-900">{s.subject_name} <span className="text-slate-500 font-normal">({s.class_name})</span></p>
                            <p className="text-[11px] text-slate-500">{s.start_time}–{s.end_time} • {s.teacher_name} {s.room && `• Rm ${s.room}`}</p>
                          </div>
                          {isAdmin && (
                            <button onClick={() => delSlotMut.mutate(s.id)} className="text-slate-400 hover:text-red-600"><Trash2 className="h-3.5 w-3.5" /></button>
                          )}
                        </div>
                      ))
                    )}
                  </CardContent>
                </Card>
              );
            })}
          </div>
        </div>
      )}

      {tab === 'calendar' && (
        <div className="grid lg:grid-cols-3 gap-6">
          <div className="lg:col-span-2 space-y-3">
            {events.length === 0 ? (
              <Card className="p-8 text-center text-sm text-slate-500">No school calendar events added yet.</Card>
            ) : (
              events.map((ev: any) => (
                <Card key={ev.id} className="p-4 flex items-center justify-between gap-4">
                  <div className="flex items-center gap-3">
                    <div className="h-10 w-10 rounded-xl bg-blue-50 text-blue-600 flex items-center justify-center"><Calendar className="h-5 w-5" /></div>
                    <div>
                      <p className="text-sm font-bold text-slate-900">{ev.title}</p>
                      <p className="text-xs text-slate-500">{formatDate(ev.start_date)} – {formatDate(ev.end_date)} {ev.location && `• ${ev.location}`}</p>
                    </div>
                  </div>
                  <Badge tone="blue">{ev.event_type}</Badge>
                </Card>
              ))
            )}
          </div>
          {canAddEvent && (
            <Card className="p-5 h-fit">
              <h3 className="text-sm font-bold text-slate-900 mb-3">Add Calendar Event</h3>
              <form onSubmit={(e) => { e.preventDefault(); createEventMut.mutate(); }} className="space-y-3">
                <Input required placeholder="Event Title" value={eventForm.title} onChange={(e) => setEventForm({ ...eventForm, title: e.target.value })} />
                <Select value={eventForm.event_type} onChange={(e) => setEventForm({ ...eventForm, event_type: e.target.value })}>
                  <option value="event">School Event</option>
                  <option value="holiday">Holiday</option>
                  <option value="ptm">Parent-Teacher Meeting</option>
                  <option value="exam">Exam Window</option>
                </Select>
                <Input type="datetime-local" required value={eventForm.start_date} onChange={(e) => setEventForm({ ...eventForm, start_date: e.target.value })} />
                <Input type="datetime-local" required value={eventForm.end_date} onChange={(e) => setEventForm({ ...eventForm, end_date: e.target.value })} />
                <Input placeholder="Location" value={eventForm.location} onChange={(e) => setEventForm({ ...eventForm, location: e.target.value })} />
                <Button type="submit" className="w-full">Add Event</Button>
              </form>
            </Card>
          )}
        </div>
      )}

      {tab === 'classes' && isAdmin && (
        <div className="grid lg:grid-cols-2 gap-6">
          <Card className="p-5 space-y-4">
            <h3 className="text-sm font-bold text-slate-900">Create Class / Section</h3>
            <form onSubmit={(e) => { e.preventDefault(); createClassMut.mutate(); }} className="grid grid-cols-2 gap-3">
              <Input required placeholder="Class Name (e.g. Grade 8)" value={classForm.name} onChange={(e) => setClassForm({ ...classForm, name: e.target.value })} />
              <Input required placeholder="Section (e.g. A)" value={classForm.section} onChange={(e) => setClassForm({ ...classForm, section: e.target.value })} />
              <Input type="number" placeholder="Grade Level" value={classForm.grade_level} onChange={(e) => setClassForm({ ...classForm, grade_level: e.target.value })} />
              <Input placeholder="Room #" value={classForm.room_number} onChange={(e) => setClassForm({ ...classForm, room_number: e.target.value })} />
              <Button type="submit" className="col-span-2">Create Class</Button>
            </form>
            <div className="divide-y divide-slate-100 text-xs">
              {classes.map((c: any) => (
                <div key={c.id} className="py-2.5 flex justify-between">
                  <span className="font-bold text-slate-800">{c.name} {c.section}</span>
                  <span className="text-slate-500">{c.students_count} students • Rm {c.room_number || '—'}</span>
                </div>
              ))}
            </div>
          </Card>

          <Card className="p-5 space-y-4">
            <h3 className="text-sm font-bold text-slate-900">Create Subject</h3>
            <form onSubmit={(e) => { e.preventDefault(); createSubjMut.mutate(); }} className="grid grid-cols-2 gap-3">
              <Select required value={subjForm.class_id} onChange={(e) => setSubjForm({ ...subjForm, class_id: e.target.value })}>
                <option value="">Class</option>
                {classes.map((c: any) => <option key={c.id} value={c.id}>{c.name} {c.section}</option>)}
              </Select>
              <Input required placeholder="Subject Name" value={subjForm.name} onChange={(e) => setSubjForm({ ...subjForm, name: e.target.value })} />
              <Input required placeholder="Code (e.g. MATH8)" value={subjForm.code} onChange={(e) => setSubjForm({ ...subjForm, code: e.target.value })} />
              <Select value={subjForm.teacher_id} onChange={(e) => setSubjForm({ ...subjForm, teacher_id: e.target.value })}>
                <option value="">Assign Teacher</option>
                {teachers.map((t: any) => <option key={t.id} value={t.id}>{t.full_name}</option>)}
              </Select>
              <Button type="submit" className="col-span-2">Create Subject</Button>
            </form>
            <div className="divide-y divide-slate-100 text-xs max-h-60 overflow-y-auto">
              {subjects.map((s: any) => (
                <div key={s.id} className="py-2.5 flex justify-between">
                  <span className="font-bold text-slate-800">{s.name} ({s.code})</span>
                  <span className="text-slate-500">{s.class_name} • {s.teacher_name}</span>
                </div>
              ))}
            </div>
          </Card>
        </div>
      )}
    </div>
  );
}
