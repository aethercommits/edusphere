import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { CheckCircle2, ClipboardList, Plus, Trophy, Upload } from 'lucide-react';
import { api } from '@/api/client';
import { useAuth } from '@/contexts/AuthContext';
import { Badge, Button, Card, CardContent, CardHeader, Input, Modal, Select, Textarea } from '@/components/ui/primitives';
import { formatDate } from '@/lib/utils';

export function TasksHomeworkPage() {
  const { user, activeChildId } = useAuth();
  const qc = useQueryClient();
  const canCreate = ['school_admin', 'principal', 'vice_principal', 'teacher'].includes(user?.role || '');

  const [createOpen, setCreateOpen] = useState(false);
  const [submitTask, setSubmitTask] = useState<any>(null);
  const [gradeTask, setGradeTask] = useState<any>(null);
  const [filter, setFilter] = useState<'all' | 'pending' | 'completed'>('all');

  const [form, setForm] = useState({
    class_id: '',
    subject_id: '',
    title: '',
    description: '',
    task_type: 'homework',
    due_date: '',
    max_marks: '100',
    loop_points_reward: '20',
  });
  const [taskFile, setTaskFile] = useState<File | null>(null);
  const [subContent, setSubContent] = useState('');
  const [subFile, setSubFile] = useState<File | null>(null);
  const [gradeValues, setGradeValues] = useState<Record<string, { marks: string; feedback: string }>>({});

  const { data: tasks = [] } = useQuery({
    queryKey: ['tasks', activeChildId],
    queryFn: async () =>
      (await api.get('/homework/tasks', { params: activeChildId ? { student_id: activeChildId } : {} })).data,
  });

  const { data: classes = [] } = useQuery({
    queryKey: ['classes'],
    queryFn: async () => (await api.get('/academic/classes')).data,
    enabled: canCreate,
  });

  const { data: subjects = [] } = useQuery({
    queryKey: ['subjects', form.class_id],
    queryFn: async () => (await api.get('/academic/subjects', { params: form.class_id ? { class_id: form.class_id } : {} })).data,
    enabled: canCreate,
  });

  const { data: submissions = [] } = useQuery({
    queryKey: ['task-submissions', gradeTask?.id],
    queryFn: async () => (await api.get(`/homework/tasks/${gradeTask.id}/submissions`)).data,
    enabled: Boolean(gradeTask?.id),
  });

  const { data: leaderboard = [] } = useQuery({
    queryKey: ['leaderboard'],
    queryFn: async () => (await api.get('/homework/leaderboard')).data,
  });

  const createMut = useMutation({
    mutationFn: async () => {
      const fd = new FormData();
      Object.entries(form).forEach(([k, v]) => fd.append(k, v));
      if (taskFile) fd.append('file', taskFile);
      return (await api.post('/homework/tasks', fd)).data;
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['tasks'] });
      setCreateOpen(false);
      setForm({ class_id: '', subject_id: '', title: '', description: '', task_type: 'homework', due_date: '', max_marks: '100', loop_points_reward: '20' });
      setTaskFile(null);
    },
  });

  const submitMut = useMutation({
    mutationFn: async () => {
      const fd = new FormData();
      fd.append('content', subContent);
      if (subFile) fd.append('file', subFile);
      return (await api.post(`/homework/tasks/${submitTask.id}/submit`, fd)).data;
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['tasks'] });
      qc.invalidateQueries({ queryKey: ['leaderboard'] });
      setSubmitTask(null);
      setSubContent('');
      setSubFile(null);
    },
  });

  const gradeMut = useMutation({
    mutationFn: async ({ subId, marks, feedback }: { subId: string; marks: number; feedback: string }) =>
      (await api.post(`/homework/submissions/${subId}/grade`, { marks_obtained: marks, feedback })).data,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['task-submissions', gradeTask?.id] });
      qc.invalidateQueries({ queryKey: ['leaderboard'] });
    },
  });

  const filteredTasks = tasks.filter((t: any) => {
    if (filter === 'pending') return !t.my_submission;
    if (filter === 'completed') return Boolean(t.my_submission);
    return true;
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-extrabold text-slate-900">My Tasks & Loop Points</h1>
          <p className="text-xs text-slate-500">Digital assignments, homework submissions, grading & student rewards</p>
        </div>
        <div className="flex items-center gap-2">
          {['student', 'parent'].includes(user?.role || '') && (
            <div className="inline-flex rounded-xl bg-white border border-slate-200 p-1">
              {(['all', 'pending', 'completed'] as const).map((tab) => (
                <button
                  key={tab}
                  onClick={() => setFilter(tab)}
                  className={`px-3 py-1.5 rounded-lg text-xs font-bold capitalize ${
                    filter === tab ? 'bg-[var(--brand-primary,#1D4ED8)] text-white' : 'text-slate-600'
                  }`}
                >
                  {tab}
                </button>
              ))}
            </div>
          )}
          {canCreate && (
            <Button onClick={() => setCreateOpen(true)}>
              <Plus className="h-4 w-4" /> Assign Task
            </Button>
          )}
        </div>
      </div>

      <div className="grid lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 space-y-4">
          {filteredTasks.length === 0 ? (
            <Card className="p-8 text-center text-sm text-slate-500">No tasks match this filter.</Card>
          ) : (
            filteredTasks.map((t: any) => (
              <Card key={t.id} className="p-5">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <h3 className="text-base font-bold text-slate-900">{t.title}</h3>
                      <Badge tone="blue">{t.task_type}</Badge>
                      <Badge tone="green">+{t.loop_points_reward} Loop Pts</Badge>
                      {t.my_submission && (
                        <Badge tone={t.my_submission.status === 'graded' ? 'purple' : 'green'}>
                          <CheckCircle2 className="h-3 w-3" /> {t.my_submission.status}
                        </Badge>
                      )}
                    </div>
                    <p className="text-xs text-slate-500">
                      {t.class_name} • {t.subject_name} • Assigned by {t.teacher_name} • Due {formatDate(t.due_date)}
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    {t.attachment_url && (
                      <a href={t.attachment_url} target="_blank" rel="noreferrer">
                        <Button size="sm" variant="outline">Attachment</Button>
                      </a>
                    )}
                    {user?.role === 'student' && (
                      <Button size="sm" onClick={() => setSubmitTask(t)}>
                        {t.my_submission ? 'Update Submission' : 'Submit Task'}
                      </Button>
                    )}
                    {canCreate && (
                      <Button size="sm" variant="outline" onClick={() => setGradeTask(t)}>
                        Submissions ({t.submissions_count})
                      </Button>
                    )}
                  </div>
                </div>
                <p className="mt-3 text-sm text-slate-700 whitespace-pre-wrap">{t.description}</p>
                {t.my_submission && (
                  <div className="mt-3 rounded-xl bg-slate-50 border border-slate-200/70 p-3 text-xs space-y-1">
                    <p><b>Submitted:</b> {formatDate(t.my_submission.submitted_at)}</p>
                    {t.my_submission.marks_obtained !== null && (
                      <p><b>Grade:</b> {t.my_submission.marks_obtained} / {t.max_marks} {t.my_submission.feedback && `— ${t.my_submission.feedback}`}</p>
                    )}
                  </div>
                )}
              </Card>
            ))
          )}
        </div>

        <Card className="h-fit">
          <CardHeader>
            <div className="flex items-center gap-2">
              <Trophy className="h-4 w-4 text-amber-500" />
              <h2 className="text-sm font-bold text-slate-900">Loop Points Leaderboard</h2>
            </div>
          </CardHeader>
          <CardContent className="space-y-3">
            {leaderboard.length === 0 ? (
              <p className="text-xs text-slate-500">Students earn Loop Points when submitting and completing tasks.</p>
            ) : (
              leaderboard.map((row: any) => (
                <div key={row.student_id} className="flex items-center justify-between gap-2 rounded-xl bg-slate-50 px-3 py-2.5">
                  <div className="min-w-0">
                    <p className="text-xs font-bold text-slate-900 truncate">#{row.rank} {row.full_name}</p>
                    <p className="text-[11px] text-slate-500">{row.class_name}</p>
                  </div>
                  <Badge tone="amber">{row.loop_points} pts</Badge>
                </div>
              ))
            )}
          </CardContent>
        </Card>
      </div>

      {/* Create Task Modal */}
      <Modal open={createOpen} onClose={() => setCreateOpen(false)} title="Assign New Task / Homework">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            createMut.mutate();
          }}
          className="space-y-3"
        >
          <div className="grid sm:grid-cols-2 gap-3">
            <div>
              <label className="text-xs font-semibold text-slate-700">Class *</label>
              <Select required value={form.class_id} onChange={(e) => setForm({ ...form, class_id: e.target.value })}>
                <option value="">Select Class</option>
                {classes.map((c: any) => (
                  <option key={c.id} value={c.id}>{c.name} {c.section}</option>
                ))}
              </Select>
            </div>
            <div>
              <label className="text-xs font-semibold text-slate-700">Subject</label>
              <Select value={form.subject_id} onChange={(e) => setForm({ ...form, subject_id: e.target.value })}>
                <option value="">General</option>
                {subjects.map((s: any) => (
                  <option key={s.id} value={s.id}>{s.name}</option>
                ))}
              </Select>
            </div>
          </div>
          <Input required placeholder="Task Title" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} />
          <Textarea required rows={3} placeholder="Instructions & learning objectives..." value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
          <div className="grid sm:grid-cols-3 gap-3">
            <div>
              <label className="text-xs font-semibold text-slate-700">Type</label>
              <Select value={form.task_type} onChange={(e) => setForm({ ...form, task_type: e.target.value })}>
                <option value="homework">Homework</option>
                <option value="assignment">Assignment</option>
                <option value="project">Project</option>
                <option value="quiz">Quiz</option>
              </Select>
            </div>
            <div>
              <label className="text-xs font-semibold text-slate-700">Max Marks</label>
              <Input type="number" value={form.max_marks} onChange={(e) => setForm({ ...form, max_marks: e.target.value })} />
            </div>
            <div>
              <label className="text-xs font-semibold text-slate-700">Loop Points</label>
              <Input type="number" value={form.loop_points_reward} onChange={(e) => setForm({ ...form, loop_points_reward: e.target.value })} />
            </div>
          </div>
          <div>
            <label className="text-xs font-semibold text-slate-700">Due Date & Time *</label>
            <Input type="datetime-local" required value={form.due_date} onChange={(e) => setForm({ ...form, due_date: e.target.value })} />
          </div>
          <div>
            <label className="text-xs font-semibold text-slate-700">Attachment (Optional)</label>
            <Input type="file" onChange={(e) => setTaskFile(e.target.files?.[0] || null)} />
          </div>
          <Button type="submit" className="w-full" disabled={createMut.isPending}>
            {createMut.isPending ? 'Publishing...' : 'Publish Task'}
          </Button>
        </form>
      </Modal>

      {/* Student Submit Modal */}
      <Modal open={Boolean(submitTask)} onClose={() => setSubmitTask(null)} title={`Submit: ${submitTask?.title || ''}`}>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            submitMut.mutate();
          }}
          className="space-y-4"
        >
          <Textarea
            rows={4}
            placeholder="Write your response or notes..."
            value={subContent}
            onChange={(e) => setSubContent(e.target.value)}
          />
          <div>
            <label className="text-xs font-semibold text-slate-700 flex items-center gap-1.5 mb-1">
              <Upload className="h-3.5 w-3.5" /> Attach File (PDF, Doc, Image)
            </label>
            <Input type="file" onChange={(e) => setSubFile(e.target.files?.[0] || null)} />
          </div>
          <Button type="submit" className="w-full" disabled={submitMut.isPending}>
            {submitMut.isPending ? 'Submitting...' : 'Submit Assignment'}
          </Button>
        </form>
      </Modal>

      {/* Teacher Grading Modal */}
      <Modal open={Boolean(gradeTask)} onClose={() => setGradeTask(null)} title={`Submissions: ${gradeTask?.title || ''}`} maxWidth="max-w-2xl">
        <div className="space-y-4">
          {submissions.length === 0 ? (
            <p className="text-xs text-slate-500 text-center py-6">No student submissions yet.</p>
          ) : (
            submissions.map((s: any) => {
              const val = gradeValues[s.id] || { marks: String(s.marks_obtained ?? gradeTask?.max_marks ?? 100), feedback: s.feedback || '' };
              return (
                <div key={s.id} className="rounded-xl border border-slate-200 p-4 space-y-2.5">
                  <div className="flex items-center justify-between">
                    <div>
                      <p className="text-sm font-bold text-slate-900">{s.student_name}</p>
                      <p className="text-[11px] text-slate-500">Submitted {formatDate(s.submitted_at)}</p>
                    </div>
                    <Badge tone={s.status === 'graded' ? 'green' : 'amber'}>{s.status}</Badge>
                  </div>
                  {s.content && <p className="text-xs text-slate-700 bg-slate-50 p-2.5 rounded-lg">{s.content}</p>}
                  {s.attachment_url && (
                    <a href={s.attachment_url} target="_blank" rel="noreferrer" className="text-xs font-semibold text-blue-700 hover:underline block">
                      Download Student Attachment →
                    </a>
                  )}
                  <div className="flex flex-wrap gap-2 pt-1">
                    <Input
                      type="number"
                      className="w-28"
                      value={val.marks}
                      onChange={(e) => setGradeValues({ ...gradeValues, [s.id]: { ...val, marks: e.target.value } })}
                      placeholder="Marks"
                    />
                    <Input
                      className="flex-1"
                      value={val.feedback}
                      onChange={(e) => setGradeValues({ ...gradeValues, [s.id]: { ...val, feedback: e.target.value } })}
                      placeholder="Feedback for student"
                    />
                    <Button
                      size="sm"
                      onClick={() => gradeMut.mutate({ subId: s.id, marks: Number(val.marks), feedback: val.feedback })}
                    >
                      Save Grade
                    </Button>
                  </div>
                </div>
              );
            })
          )}
        </div>
      </Modal>
    </div>
  );
}
