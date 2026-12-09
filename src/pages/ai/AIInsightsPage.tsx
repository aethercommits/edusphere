import React, { useEffect, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { AlertTriangle, Sparkles, TrendingUp } from 'lucide-react';
import { api } from '@/api/client';
import { useAuth } from '@/contexts/AuthContext';
import { Badge, Card, CardContent, CardHeader, Select } from '@/components/ui/primitives';

export function AIInsightsPage() {
  const { user, activeChildId } = useAuth();
  const isStaff = ['school_admin', 'principal', 'vice_principal', 'teacher', 'accountant'].includes(user?.role || '');
  const [studentId, setStudentId] = useState('');

  const { data: schoolInsights } = useQuery({
    queryKey: ['ai-insights'],
    queryFn: async () => (await api.get('/ai/insights')).data,
    enabled: isStaff,
  });

  const { data: students = [] } = useQuery({
    queryKey: ['students'],
    queryFn: async () => (await api.get('/academic/students')).data,
    enabled: isStaff || user?.role === 'student',
  });

  useEffect(() => {
    if (user?.role === 'parent' && activeChildId) setStudentId(activeChildId);
    else if (user?.role === 'student' && students.length > 0) {
      const me = students.find((s: any) => s.user_id === user.id);
      if (me) setStudentId(me.id);
    } else if (isStaff && students.length > 0 && !studentId) {
      setStudentId(students[0].id);
    }
  }, [user, activeChildId, students]);

  const { data: analysis } = useQuery({
    queryKey: ['ai-student-analysis', studentId],
    queryFn: async () => (await api.get(`/ai/student-analysis/${studentId}`)).data,
    enabled: Boolean(studentId),
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-extrabold text-slate-900">AI Insights & Performance Intelligence</h1>
        <p className="text-xs text-slate-500">Attendance risk prediction, learning recommendations & automated progress summaries</p>
      </div>

      {isStaff && schoolInsights && (
        <div className="grid lg:grid-cols-2 gap-6">
          <Card>
            <CardHeader>
              <div className="flex items-center gap-2"><Sparkles className="h-4 w-4 text-blue-600" /><h2 className="text-sm font-bold text-slate-900">Campus AI Diagnostics</h2></div>
            </CardHeader>
            <CardContent className="space-y-3">
              {schoolInsights.insights.map((ins: any, i: number) => (
                <div key={i} className="rounded-xl border border-slate-100 bg-slate-50 p-3.5">
                  <div className="flex justify-between gap-2">
                    <span className="text-xs font-bold text-slate-900">{ins.title}</span>
                    <Badge tone={ins.severity === 'high' ? 'red' : ins.severity === 'medium' ? 'amber' : 'green'}>{ins.severity}</Badge>
                  </div>
                  <p className="text-xs text-slate-600 mt-1">{ins.detail}</p>
                </div>
              ))}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <div className="flex items-center gap-2"><AlertTriangle className="h-4 w-4 text-amber-600" /><h2 className="text-sm font-bold text-slate-900">Attendance Risk Predictions</h2></div>
            </CardHeader>
            <CardContent className="space-y-2.5 max-h-80 overflow-y-auto">
              {schoolInsights.attendance_risks.length === 0 ? (
                <p className="text-xs text-slate-500">No students flagged at attendance risk.</p>
              ) : (
                schoolInsights.attendance_risks.map((r: any) => (
                  <div key={r.student_id} className="rounded-xl border border-slate-100 p-3 text-xs space-y-1">
                    <div className="flex justify-between">
                      <span className="font-bold text-slate-900">{r.student_name} ({r.class_name})</span>
                      <Badge tone={r.risk_level === 'high' ? 'red' : 'amber'}>Risk {r.risk_score}/100</Badge>
                    </div>
                    <p className="text-slate-600">{r.recommendation}</p>
                  </div>
                ))
              )}
            </CardContent>
          </Card>
        </div>
      )}

      <Card>
        <CardHeader>
          <div className="flex items-center gap-2"><TrendingUp className="h-4 w-4 text-emerald-600" /><h2 className="text-sm font-bold text-slate-900">Student Progress & Learning Recommendations</h2></div>
          {isStaff && (
            <Select className="w-64" value={studentId} onChange={(e) => setStudentId(e.target.value)}>
              <option value="">Select Student</option>
              {students.map((s: any) => <option key={s.id} value={s.id}>{s.full_name} ({s.class_name})</option>)}
            </Select>
          )}
        </CardHeader>
        <CardContent>
          {!analysis ? (
            <p className="text-xs text-slate-500">Select a student to inspect AI analysis.</p>
          ) : (
            <div className="space-y-5">
              <div className="rounded-xl bg-blue-50/70 border border-blue-200 p-4 text-xs text-blue-950 leading-relaxed">
                <b>Automated Progress Summary:</b> {analysis.progress_summary}
              </div>
              <div className="grid sm:grid-cols-4 gap-3 text-xs">
                <div className="rounded-xl bg-slate-50 p-3"><span className="text-slate-500">Attendance</span><p className="text-lg font-extrabold text-slate-900">{analysis.attendance_rate}%</p></div>
                <div className="rounded-xl bg-slate-50 p-3"><span className="text-slate-500">Task Completion</span><p className="text-lg font-extrabold text-slate-900">{analysis.homework_completion_rate}%</p></div>
                <div className="rounded-xl bg-slate-50 p-3"><span className="text-slate-500">Exam Avg</span><p className="text-lg font-extrabold text-slate-900">{analysis.overall_average !== null ? `${analysis.overall_average}%` : 'N/A'}</p></div>
                <div className="rounded-xl bg-slate-50 p-3"><span className="text-slate-500">Loop Points</span><p className="text-lg font-extrabold text-emerald-700">{analysis.loop_points}</p></div>
              </div>
              <div className="grid md:grid-cols-2 gap-4 text-xs">
                <div className="space-y-2">
                  <p className="font-bold text-slate-800">Subject Breakdown</p>
                  {analysis.subject_breakdown.length === 0 ? <p className="text-slate-500">No exam records yet.</p> : analysis.subject_breakdown.map((s: any) => (
                    <div key={s.subject} className="flex justify-between rounded-lg bg-slate-50 px-3 py-2">
                      <span className="font-semibold">{s.subject}</span>
                      <Badge tone={s.average_pct >= 75 ? 'green' : s.average_pct < 60 ? 'red' : 'amber'}>{s.average_pct}%</Badge>
                    </div>
                  ))}
                </div>
                <div className="space-y-2">
                  <p className="font-bold text-slate-800">Personalized Learning Recommendations</p>
                  {analysis.recommendations.map((rec: string, i: number) => (
                    <div key={i} className="rounded-lg border border-slate-200 p-3 text-slate-700">{rec}</div>
                  ))}
                </div>
              </div>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
