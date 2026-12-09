import React, { useEffect, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { CheckCircle2, UserCheck } from 'lucide-react';
import { api } from '@/api/client';
import { useAuth } from '@/contexts/AuthContext';
import { Badge, Button, Card, CardContent, CardHeader, Input, Select } from '@/components/ui/primitives';

export function AttendancePage() {
  const { user, activeChildId } = useAuth();
  const qc = useQueryClient();
  const canMark = ['school_admin', 'principal', 'vice_principal', 'teacher'].includes(user?.role || '');

  const [classId, setClassId] = useState('');
  const [targetDate, setTargetDate] = useState(new Date().toISOString().slice(0, 10));
  const [entries, setEntries] = useState<Record<string, { status: string; remarks: string }>>({});
  const [savedMsg, setSavedMsg] = useState('');

  const { data: classes = [] } = useQuery({
    queryKey: ['classes'],
    queryFn: async () => (await api.get('/academic/classes')).data,
    enabled: canMark,
  });

  useEffect(() => {
    if (canMark && classes.length > 0 && !classId) {
      setClassId(classes[0].id);
    }
  }, [classes, canMark, classId]);

  const { data: sheet = [] } = useQuery({
    queryKey: ['attendance-sheet', classId, targetDate],
    queryFn: async () => (await api.get('/attendance/class-sheet', { params: { class_id: classId, target_date: targetDate } })).data,
    enabled: canMark && Boolean(classId),
  });

  useEffect(() => {
    const next: Record<string, { status: string; remarks: string }> = {};
    sheet.forEach((row: any) => {
      next[row.student_id] = { status: row.status, remarks: row.remarks || '' };
    });
    setEntries(next);
  }, [sheet]);

  const { data: recordsData } = useQuery({
    queryKey: ['attendance-records', activeChildId],
    queryFn: async () =>
      (await api.get('/attendance/records', { params: activeChildId ? { student_id: activeChildId } : {} })).data,
  });

  const markMut = useMutation({
    mutationFn: async () => {
      const payload = {
        class_id: classId,
        date: targetDate,
        entries: Object.entries(entries).map(([student_id, val]) => ({
          student_id,
          status: val.status,
          remarks: val.remarks,
        })),
      };
      return (await api.post('/attendance/mark', payload)).data;
    },
    onSuccess: (res) => {
      setSavedMsg(`Attendance saved for ${res.marked_count} students on ${res.date}.`);
      qc.invalidateQueries({ queryKey: ['attendance-records'] });
      qc.invalidateQueries({ queryKey: ['school-dashboard'] });
    },
  });

  const markAllPresent = () => {
    const next: Record<string, { status: string; remarks: string }> = {};
    sheet.forEach((r: any) => {
      next[r.student_id] = { status: 'present', remarks: entries[r.student_id]?.remarks || '' };
    });
    setEntries(next);
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-extrabold text-slate-900">Attendance Management</h1>
        <p className="text-xs text-slate-500">Daily roll call, automated parent absence alerts & attendance history</p>
      </div>

      {canMark && (
        <Card>
          <CardHeader>
            <div className="flex flex-wrap items-center gap-3">
              <Select className="w-52" value={classId} onChange={(e) => setClassId(e.target.value)}>
                <option value="">Select Class</option>
                {classes.map((c: any) => (
                  <option key={c.id} value={c.id}>{c.name} {c.section}</option>
                ))}
              </Select>
              <Input type="date" className="w-44" value={targetDate} onChange={(e) => setTargetDate(e.target.value)} />
            </div>
            <div className="flex gap-2">
              <Button size="sm" variant="outline" onClick={markAllPresent} disabled={sheet.length === 0}>
                Mark All Present
              </Button>
              <Button size="sm" onClick={() => markMut.mutate()} disabled={markMut.isPending || sheet.length === 0}>
                <UserCheck className="h-4 w-4" /> {markMut.isPending ? 'Saving...' : 'Save Attendance'}
              </Button>
            </div>
          </CardHeader>
          <CardContent className="p-0 overflow-x-auto">
            {savedMsg && (
              <div className="m-4 rounded-xl bg-emerald-50 border border-emerald-200 px-4 py-2.5 text-xs font-semibold text-emerald-800 flex items-center gap-2">
                <CheckCircle2 className="h-4 w-4" /> {savedMsg}
              </div>
            )}
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 text-slate-500 border-b border-slate-100">
                <tr>
                  <th className="px-4 py-3">Student</th>
                  <th className="px-4 py-3">Admission #</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Remarks</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {sheet.length === 0 ? (
                  <tr>
                    <td colSpan={4} className="px-4 py-8 text-center text-slate-500">
                      No students enrolled in this class yet.
                    </td>
                  </tr>
                ) : (
                  sheet.map((row: any) => {
                    const cur = entries[row.student_id] || { status: 'present', remarks: '' };
                    return (
                      <tr key={row.student_id}>
                        <td className="px-4 py-3 font-bold text-slate-900">{row.full_name}</td>
                        <td className="px-4 py-3 font-mono text-slate-500">{row.admission_number}</td>
                        <td className="px-4 py-3">
                          <div className="flex flex-wrap gap-1.5">
                            {(['present', 'absent', 'late', 'excused'] as const).map((st) => (
                              <button
                                key={st}
                                type="button"
                                onClick={() => setEntries({ ...entries, [row.student_id]: { ...cur, status: st } })}
                                className={`px-2.5 py-1 rounded-lg text-[11px] font-bold capitalize border ${
                                  cur.status === st
                                    ? st === 'present'
                                      ? 'bg-emerald-600 text-white border-emerald-600'
                                      : st === 'absent'
                                      ? 'bg-red-600 text-white border-red-600'
                                      : 'bg-amber-500 text-white border-amber-500'
                                    : 'bg-white text-slate-600 border-slate-200'
                                }`}
                              >
                                {st}
                              </button>
                            ))}
                          </div>
                        </td>
                        <td className="px-4 py-3">
                          <Input
                            className="py-1.5 text-xs"
                            value={cur.remarks}
                            onChange={(e) => setEntries({ ...entries, [row.student_id]: { ...cur, remarks: e.target.value } })}
                            placeholder="Optional note"
                          />
                        </td>
                      </tr>
                    );
                  })
                )}
              </tbody>
            </table>
          </CardContent>
        </Card>
      )}

      {recordsData && (
        <Card>
          <CardHeader>
            <h2 className="text-sm font-bold text-slate-900">Attendance Log & Summary</h2>
            <div className="flex flex-wrap gap-2">
              <Badge tone="green">Rate: {recordsData.summary.rate}%</Badge>
              <Badge tone="blue">Present: {recordsData.summary.present}</Badge>
              <Badge tone="red">Absent: {recordsData.summary.absent}</Badge>
              <Badge tone="amber">Late: {recordsData.summary.late}</Badge>
            </div>
          </CardHeader>
          <CardContent className="p-0 overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 text-slate-500 border-b border-slate-100">
                <tr>
                  <th className="px-4 py-3">Date</th>
                  <th className="px-4 py-3">Student</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Remarks</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {recordsData.records.length === 0 ? (
                  <tr><td colSpan={4} className="px-4 py-6 text-center text-slate-500">No attendance entries logged yet.</td></tr>
                ) : (
                  recordsData.records.map((r: any) => (
                    <tr key={r.id}>
                      <td className="px-4 py-3 font-medium">{r.date}</td>
                      <td className="px-4 py-3 font-bold text-slate-900">{r.student_name}</td>
                      <td className="px-4 py-3">
                        <Badge tone={r.status === 'present' ? 'green' : r.status === 'absent' ? 'red' : 'amber'}>{r.status}</Badge>
                      </td>
                      <td className="px-4 py-3 text-slate-500">{r.remarks || '—'}</td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
