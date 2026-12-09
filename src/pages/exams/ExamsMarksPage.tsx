import React, { useEffect, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Award, FileBadge2, Plus, Printer } from 'lucide-react';
import { api } from '@/api/client';
import { useAuth } from '@/contexts/AuthContext';
import { Badge, Button, Card, CardContent, CardHeader, Input, Modal, Select } from '@/components/ui/primitives';

export function ExamsMarksPage() {
  const { user, activeChildId } = useAuth();
  const qc = useQueryClient();
  const canEdit = ['school_admin', 'principal', 'vice_principal', 'teacher'].includes(user?.role || '');

  const [tab, setTab] = useState<'exams' | 'report-card' | 'certificates'>('exams');
  const [createOpen, setCreateOpen] = useState(false);
  const [certOpen, setCertOpen] = useState(false);
  const [activeExam, setActiveExam] = useState<any>(null);
  const [selectedStudentId, setSelectedStudentId] = useState('');
  const [marksDraft, setMarksDraft] = useState<Record<string, { marks: string; remarks: string; absent: boolean }>>({});

  const [examForm, setExamForm] = useState({
    class_id: '',
    subject_id: '',
    title: '',
    exam_type: 'unit_test',
    exam_date: new Date().toISOString().slice(0, 10),
    start_time: '09:00',
    end_time: '11:00',
    max_marks: '100',
    passing_marks: '35',
    room: '',
  });
  const [certForm, setCertForm] = useState({
    student_id: '',
    title: '',
    category: 'Academic Excellence',
    description: '',
    issued_date: new Date().toISOString().slice(0, 10),
  });

  const { data: exams = [] } = useQuery({
    queryKey: ['exams'],
    queryFn: async () => (await api.get('/exams')).data,
  });

  const { data: classes = [] } = useQuery({
    queryKey: ['classes'],
    queryFn: async () => (await api.get('/academic/classes')).data,
    enabled: canEdit,
  });

  const { data: subjects = [] } = useQuery({
    queryKey: ['subjects', examForm.class_id],
    queryFn: async () => (await api.get('/academic/subjects', { params: examForm.class_id ? { class_id: examForm.class_id } : {} })).data,
    enabled: canEdit,
  });

  const { data: students = [] } = useQuery({
    queryKey: ['students'],
    queryFn: async () => (await api.get('/academic/students')).data,
    enabled: canEdit || user?.role === 'student',
  });

  useEffect(() => {
    if (user?.role === 'parent' && activeChildId) {
      setSelectedStudentId(activeChildId);
    } else if (user?.role === 'student' && students.length > 0) {
      const me = students.find((s: any) => s.user_id === user.id);
      if (me) setSelectedStudentId(me.id);
    } else if (canEdit && students.length > 0 && !selectedStudentId) {
      setSelectedStudentId(students[0].id);
    }
  }, [user, activeChildId, students]);

  const { data: marksSheet = [] } = useQuery({
    queryKey: ['exam-marks', activeExam?.id],
    queryFn: async () => (await api.get(`/exams/${activeExam.id}/marks`)).data,
    enabled: Boolean(activeExam?.id),
  });

  useEffect(() => {
    const next: Record<string, { marks: string; remarks: string; absent: boolean }> = {};
    marksSheet.forEach((m: any) => {
      next[m.student_id] = { marks: String(m.marks_obtained ?? 0), remarks: m.remarks || '', absent: Boolean(m.is_absent) };
    });
    setMarksDraft(next);
  }, [marksSheet]);

  const { data: reportCard } = useQuery({
    queryKey: ['report-card', selectedStudentId],
    queryFn: async () => (await api.get(`/exams/report-card/${selectedStudentId}`)).data,
    enabled: Boolean(selectedStudentId) && tab === 'report-card',
  });

  const { data: certificates = [] } = useQuery({
    queryKey: ['certificates', selectedStudentId],
    queryFn: async () => (await api.get('/exams/certificates')).data,
  });

  const createExamMut = useMutation({
    mutationFn: async () =>
      (await api.post('/exams', {
        ...examForm,
        subject_id: examForm.subject_id || null,
        max_marks: Number(examForm.max_marks),
        passing_marks: Number(examForm.passing_marks),
      })).data,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['exams'] });
      setCreateOpen(false);
    },
  });

  const saveMarksMut = useMutation({
    mutationFn: async () => {
      const entries = Object.entries(marksDraft).map(([student_id, v]) => ({
        student_id,
        marks_obtained: Number(v.marks || 0),
        remarks: v.remarks,
        is_absent: v.absent,
      }));
      return (await api.post(`/exams/${activeExam.id}/marks`, { entries })).data;
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['exam-marks', activeExam?.id] });
      qc.invalidateQueries({ queryKey: ['report-card'] });
      setActiveExam(null);
    },
  });

  const createCertMut = useMutation({
    mutationFn: async () => (await api.post('/exams/certificates', certForm)).data,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['certificates'] });
      setCertOpen(false);
    },
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4 no-print">
        <div>
          <h1 className="text-2xl font-extrabold text-slate-900">Exams, Marks & Report Cards</h1>
          <p className="text-xs text-slate-500">Schedule examinations, record marks, issue certificates & download report cards</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <div className="inline-flex rounded-xl bg-white border border-slate-200 p-1">
            {([
              ['exams', 'Exam Schedule'],
              ['report-card', 'Report Card'],
              ['certificates', 'Certificates'],
            ] as const).map(([k, lbl]) => (
              <button
                key={k}
                onClick={() => setTab(k)}
                className={`px-3 py-1.5 rounded-lg text-xs font-bold ${
                  tab === k ? 'bg-[var(--brand-primary,#1D4ED8)] text-white' : 'text-slate-600'
                }`}
              >
                {lbl}
              </button>
            ))}
          </div>
          {canEdit && tab === 'exams' && (
            <Button onClick={() => setCreateOpen(true)}><Plus className="h-4 w-4" /> Schedule Exam</Button>
          )}
          {canEdit && tab === 'certificates' && (
            <Button onClick={() => setCertOpen(true)}><Plus className="h-4 w-4" /> Issue Certificate</Button>
          )}
        </div>
      </div>

      {tab === 'exams' && (
        <Card>
          <CardContent className="p-0 overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 text-slate-500 border-b border-slate-100">
                <tr>
                  <th className="px-4 py-3">Exam</th>
                  <th className="px-4 py-3">Class & Subject</th>
                  <th className="px-4 py-3">Date & Time</th>
                  <th className="px-4 py-3">Marks</th>
                  {canEdit && <th className="px-4 py-3 text-right">Action</th>}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {exams.length === 0 ? (
                  <tr><td colSpan={5} className="px-4 py-8 text-center text-slate-500">No exams scheduled yet.</td></tr>
                ) : (
                  exams.map((ex: any) => (
                    <tr key={ex.id}>
                      <td className="px-4 py-3">
                        <p className="font-bold text-slate-900">{ex.title}</p>
                        <Badge tone="purple">{ex.exam_type}</Badge>
                      </td>
                      <td className="px-4 py-3">{ex.class_name} • {ex.subject_name}</td>
                      <td className="px-4 py-3">{ex.exam_date} ({ex.start_time}–{ex.end_time})</td>
                      <td className="px-4 py-3">Max {ex.max_marks} (Pass {ex.passing_marks})</td>
                      {canEdit && (
                        <td className="px-4 py-3 text-right">
                          <Button size="sm" variant="outline" onClick={() => setActiveExam(ex)}>Enter Marks</Button>
                        </td>
                      )}
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </CardContent>
        </Card>
      )}

      {tab === 'report-card' && (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3 no-print">
            {canEdit && (
              <Select className="w-72" value={selectedStudentId} onChange={(e) => setSelectedStudentId(e.target.value)}>
                <option value="">Select Student</option>
                {students.map((s: any) => (
                  <option key={s.id} value={s.id}>{s.full_name} ({s.class_name})</option>
                ))}
              </Select>
            )}
            <Button variant="outline" onClick={() => window.print()} disabled={!reportCard}>
              <Printer className="h-4 w-4" /> Print / Download PDF
            </Button>
          </div>

          {reportCard ? (
            <Card className="p-8 max-w-4xl mx-auto">
              <div className="flex items-center justify-between border-b border-slate-200 pb-5 mb-6">
                <div className="flex items-center gap-3">
                  <img src={reportCard.school.logo_url || '/logo-icon.png'} alt="School Logo" className="h-12 w-12 object-contain rounded-xl border border-slate-200 p-1" />
                  <div>
                    <h2 className="text-xl font-extrabold text-slate-900">{reportCard.school.name}</h2>
                    <p className="text-xs text-slate-500">Official Academic Report Card • {reportCard.school.academic_year}</p>
                  </div>
                </div>
                <div className="text-right">
                  <p className="text-2xl font-extrabold text-blue-700">{reportCard.overall_percentage}%</p>
                  <Badge tone="green">Overall Grade: {reportCard.overall_grade}</Badge>
                </div>
              </div>

              <div className="grid sm:grid-cols-4 gap-4 bg-slate-50 rounded-xl p-4 mb-6 text-xs">
                <div><span className="text-slate-500">Student:</span><p className="font-bold text-slate-900">{reportCard.student.full_name}</p></div>
                <div><span className="text-slate-500">Admission #:</span><p className="font-bold text-slate-900">{reportCard.student.admission_number}</p></div>
                <div><span className="text-slate-500">Class:</span><p className="font-bold text-slate-900">{reportCard.student.class_name}</p></div>
                <div><span className="text-slate-500">Loop Points:</span><p className="font-bold text-emerald-700">{reportCard.student.loop_points} pts</p></div>
              </div>

              <table className="w-full text-left text-xs border border-slate-200 rounded-xl overflow-hidden">
                <thead className="bg-slate-100 text-slate-600">
                  <tr>
                    <th className="px-4 py-2.5">Exam</th>
                    <th className="px-4 py-2.5">Subject</th>
                    <th className="px-4 py-2.5">Marks</th>
                    <th className="px-4 py-2.5">%</th>
                    <th className="px-4 py-2.5">Grade</th>
                    <th className="px-4 py-2.5">Result</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {reportCard.subjects.length === 0 ? (
                    <tr><td colSpan={6} className="px-4 py-6 text-center text-slate-500">No exam marks recorded yet.</td></tr>
                  ) : (
                    reportCard.subjects.map((row: any, i: number) => (
                      <tr key={i}>
                        <td className="px-4 py-2.5 font-semibold text-slate-900">{row.exam_title}</td>
                        <td className="px-4 py-2.5">{row.subject}</td>
                        <td className="px-4 py-2.5">{row.marks_obtained} / {row.max_marks}</td>
                        <td className="px-4 py-2.5">{row.percentage}%</td>
                        <td className="px-4 py-2.5 font-bold">{row.grade}</td>
                        <td className="px-4 py-2.5">
                          <Badge tone={row.passed ? 'green' : 'red'}>{row.passed ? 'Pass' : 'Needs Review'}</Badge>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>

              <div className="mt-8 flex items-center justify-between text-xs text-slate-500 pt-6 border-t border-slate-200">
                <span>Principal: <b className="text-slate-800">{reportCard.school.principal_name}</b></span>
                <span>Total: <b>{reportCard.overall_obtained} / {reportCard.overall_max}</b></span>
              </div>
            </Card>
          ) : (
            <Card className="p-8 text-center text-sm text-slate-500">Select a student to view their report card.</Card>
          )}
        </div>
      )}

      {tab === 'certificates' && (
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {certificates.length === 0 ? (
            <Card className="sm:col-span-3 p-8 text-center text-sm text-slate-500">No certificates issued yet.</Card>
          ) : (
            certificates.map((c: any) => (
              <Card key={c.id} className="p-5 border-t-4 border-t-[var(--brand-secondary,#4B7A3F)]">
                <div className="flex items-start justify-between gap-2">
                  <FileBadge2 className="h-7 w-7 text-emerald-600" />
                  <Badge tone="green">{c.category}</Badge>
                </div>
                <h3 className="mt-3 text-base font-bold text-slate-900">{c.title}</h3>
                <p className="text-xs font-semibold text-blue-700 mt-0.5">{c.student_name}</p>
                {c.description && <p className="text-xs text-slate-600 mt-2">{c.description}</p>}
                <div className="mt-4 pt-3 border-t border-slate-100 flex justify-between text-[11px] text-slate-500">
                  <span>Issued {c.issued_date}</span>
                  <span className="font-mono">{c.certificate_code}</span>
                </div>
              </Card>
            ))
          )}
        </div>
      )}

      {/* Schedule Exam Modal */}
      <Modal open={createOpen} onClose={() => setCreateOpen(false)} title="Schedule Examination">
        <form onSubmit={(e) => { e.preventDefault(); createExamMut.mutate(); }} className="space-y-3">
          <div className="grid sm:grid-cols-2 gap-3">
            <Select required value={examForm.class_id} onChange={(e) => setExamForm({ ...examForm, class_id: e.target.value })}>
              <option value="">Select Class</option>
              {classes.map((c: any) => <option key={c.id} value={c.id}>{c.name} {c.section}</option>)}
            </Select>
            <Select value={examForm.subject_id} onChange={(e) => setExamForm({ ...examForm, subject_id: e.target.value })}>
              <option value="">All / General</option>
              {subjects.map((s: any) => <option key={s.id} value={s.id}>{s.name}</option>)}
            </Select>
          </div>
          <Input required placeholder="Exam Title (e.g. Midterm Mathematics)" value={examForm.title} onChange={(e) => setExamForm({ ...examForm, title: e.target.value })} />
          <div className="grid sm:grid-cols-2 gap-3">
            <Select value={examForm.exam_type} onChange={(e) => setExamForm({ ...examForm, exam_type: e.target.value })}>
              <option value="unit_test">Unit Test</option>
              <option value="midterm">Midterm</option>
              <option value="final">Final Exam</option>
              <option value="practical">Practical</option>
            </Select>
            <Input type="date" required value={examForm.exam_date} onChange={(e) => setExamForm({ ...examForm, exam_date: e.target.value })} />
          </div>
          <div className="grid sm:grid-cols-4 gap-3">
            <Input value={examForm.start_time} onChange={(e) => setExamForm({ ...examForm, start_time: e.target.value })} placeholder="09:00" />
            <Input value={examForm.end_time} onChange={(e) => setExamForm({ ...examForm, end_time: e.target.value })} placeholder="11:00" />
            <Input type="number" value={examForm.max_marks} onChange={(e) => setExamForm({ ...examForm, max_marks: e.target.value })} placeholder="Max" />
            <Input type="number" value={examForm.passing_marks} onChange={(e) => setExamForm({ ...examForm, passing_marks: e.target.value })} placeholder="Pass" />
          </div>
          <Button type="submit" className="w-full" disabled={createExamMut.isPending}>Schedule Exam</Button>
        </form>
      </Modal>

      {/* Bulk Marks Entry Modal */}
      <Modal open={Boolean(activeExam)} onClose={() => setActiveExam(null)} title={`Record Marks: ${activeExam?.title || ''}`} maxWidth="max-w-2xl">
        <div className="space-y-3">
          {marksSheet.length === 0 ? (
            <p className="text-xs text-slate-500 text-center py-4">No students enrolled in this class.</p>
          ) : (
            <>
              {marksSheet.map((row: any) => {
                const d = marksDraft[row.student_id] || { marks: '0', remarks: '', absent: false };
                return (
                  <div key={row.student_id} className="grid grid-cols-12 items-center gap-2 border-b border-slate-100 pb-2 text-xs">
                    <div className="col-span-4 font-bold text-slate-900 truncate">{row.student_name}</div>
                    <div className="col-span-2">
                      <Input
                        type="number"
                        disabled={d.absent}
                        value={d.marks}
                        onChange={(e) => setMarksDraft({ ...marksDraft, [row.student_id]: { ...d, marks: e.target.value } })}
                      />
                    </div>
                    <div className="col-span-4">
                      <Input
                        value={d.remarks}
                        placeholder="Remarks"
                        onChange={(e) => setMarksDraft({ ...marksDraft, [row.student_id]: { ...d, remarks: e.target.value } })}
                      />
                    </div>
                    <label className="col-span-2 flex items-center gap-1 text-[11px] text-slate-600">
                      <input
                        type="checkbox"
                        checked={d.absent}
                        onChange={(e) => setMarksDraft({ ...marksDraft, [row.student_id]: { ...d, absent: e.target.checked } })}
                      />
                      Absent
                    </label>
                  </div>
                );
              })}
              <Button className="w-full mt-3" onClick={() => saveMarksMut.mutate()} disabled={saveMarksMut.isPending}>
                Save All Marks
              </Button>
            </>
          )}
        </div>
      </Modal>

      {/* Issue Certificate Modal */}
      <Modal open={certOpen} onClose={() => setCertOpen(false)} title="Issue Student Certificate">
        <form onSubmit={(e) => { e.preventDefault(); createCertMut.mutate(); }} className="space-y-3">
          <Select required value={certForm.student_id} onChange={(e) => setCertForm({ ...certForm, student_id: e.target.value })}>
            <option value="">Select Student</option>
            {students.map((s: any) => <option key={s.id} value={s.id}>{s.full_name} ({s.class_name})</option>)}
          </Select>
          <Input required placeholder="Certificate Title (e.g. Honor Roll Q1)" value={certForm.title} onChange={(e) => setCertForm({ ...certForm, title: e.target.value })} />
          <Input placeholder="Category" value={certForm.category} onChange={(e) => setCertForm({ ...certForm, category: e.target.value })} />
          <Input placeholder="Description" value={certForm.description} onChange={(e) => setCertForm({ ...certForm, description: e.target.value })} />
          <Input type="date" required value={certForm.issued_date} onChange={(e) => setCertForm({ ...certForm, issued_date: e.target.value })} />
          <Button type="submit" className="w-full" disabled={createCertMut.isPending}>Issue Certificate</Button>
        </form>
      </Modal>
    </div>
  );
}
