import React from 'react';
import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import {
  ArcElement,
  BarElement,
  CategoryScale,
  Chart as ChartJS,
  Filler,
  Legend,
  LinearScale,
  LineElement,
  PointElement,
  Title,
  Tooltip,
} from 'chart.js';
import { Doughnut, Line } from 'react-chartjs-2';
import { motion } from 'framer-motion';
import {
  Award,
  Bell,
  BookOpen,
  Building2,
  Calendar,
  CheckCircle2,
  ClipboardList,
  CreditCard,
  GraduationCap,
  Sparkles,
  Trophy,
  UserCheck,
  Users,
} from 'lucide-react';
import { api } from '@/api/client';
import { useAuth } from '@/contexts/AuthContext';
import { Badge, Button, Card, CardContent, CardHeader } from '@/components/ui/primitives';
import { formatCurrency, formatDate } from '@/lib/utils';

ChartJS.register(CategoryScale, LinearScale, PointElement, LineElement, BarElement, ArcElement, Title, Tooltip, Legend, Filler);

function StatCard({
  label,
  value,
  sub,
  icon: Icon,
  tone = 'blue',
}: {
  label: string;
  value: string | number;
  sub?: string;
  icon: React.ComponentType<{ className?: string }>;
  tone?: 'blue' | 'green' | 'amber' | 'purple';
}) {
  const colors = {
    blue: 'bg-blue-50 text-blue-600',
    green: 'bg-emerald-50 text-emerald-600',
    amber: 'bg-amber-50 text-amber-600',
    purple: 'bg-violet-50 text-violet-600',
  };
  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }}>
      <Card className="p-5">
        <div className="flex items-start justify-between gap-3">
          <div>
            <p className="text-xs font-semibold text-slate-500">{label}</p>
            <p className="mt-1.5 text-2xl font-extrabold text-slate-900">{value}</p>
            {sub && <p className="mt-1 text-[11px] text-slate-500">{sub}</p>}
          </div>
          <div className={`h-10 w-10 rounded-xl flex items-center justify-center shrink-0 ${colors[tone]}`}>
            <Icon className="h-5 w-5" />
          </div>
        </div>
      </Card>
    </motion.div>
  );
}

export function DashboardPage() {
  const { user, activeChildId } = useAuth();

  if (user?.role === 'super_admin') {
    return <SuperAdminHome />;
  }

  const { data: dash, isLoading } = useQuery({
    queryKey: ['school-dashboard'],
    queryFn: async () => (await api.get('/school/dashboard')).data,
  });

  const { data: tasks = [] } = useQuery({
    queryKey: ['tasks', activeChildId],
    queryFn: async () =>
      (await api.get('/homework/tasks', { params: activeChildId ? { student_id: activeChildId } : {} })).data,
    enabled: ['student', 'parent', 'teacher'].includes(user?.role || ''),
  });

  const { data: attData } = useQuery({
    queryKey: ['attendance-records', activeChildId],
    queryFn: async () =>
      (await api.get('/attendance/records', { params: activeChildId ? { student_id: activeChildId } : {} })).data,
    enabled: ['student', 'parent'].includes(user?.role || ''),
  });

  const { data: leaderboard = [] } = useQuery({
    queryKey: ['leaderboard'],
    queryFn: async () => (await api.get('/homework/leaderboard')).data,
    enabled: ['student', 'parent', 'teacher'].includes(user?.role || ''),
  });

  const { data: aiInsights } = useQuery({
    queryKey: ['ai-insights'],
    queryFn: async () => (await api.get('/ai/insights')).data,
    enabled: ['school_admin', 'principal', 'vice_principal', 'teacher', 'accountant'].includes(user?.role || '') && Boolean(user?.school?.ai_enabled),
  });

  if (isLoading || !dash) {
    return <div className="p-8 text-sm text-slate-500">Loading workspace dashboard...</div>;
  }

  const m = dash.metrics;

  // Student or Parent Loop Learning Home Hub
  if (user?.role === 'student' || user?.role === 'parent') {
    const pendingTasks = tasks.filter((t: any) => !t.my_submission);
    const myRank = leaderboard.find((l: any) => l.full_name === user.full_name || l.student_id === activeChildId);

    return (
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-extrabold text-slate-900">
              Welcome back, {user.full_name}
            </h1>
            <p className="text-xs text-slate-500 mt-0.5">
              {user.school?.name} • Loop Learning {user.role === 'parent' ? 'Parent Portal' : 'Student Portal'}
            </p>
          </div>
          <div className="flex gap-2">
            <Link to="/tasks">
              <Button size="sm">View My Tasks</Button>
            </Link>
            <Link to="/id-card">
              <Button size="sm" variant="outline">Digital ID Card</Button>
            </Link>
          </div>
        </div>

        <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <StatCard label="Pending Tasks" value={pendingTasks.length} sub={`${tasks.length} total assigned`} icon={ClipboardList} tone="blue" />
          <StatCard label="Attendance Rate" value={`${attData?.summary?.rate ?? 100}%`} sub={`${attData?.summary?.total ?? 0} sessions logged`} icon={UserCheck} tone="green" />
          <StatCard label="Loop Points" value={myRank?.loop_points ?? 0} sub={myRank ? `Campus Rank #${myRank.rank}` : 'Complete tasks to earn'} icon={Trophy} tone="amber" />
          <StatCard label="Upcoming Exams" value={m.upcoming_exams_count} sub="Scheduled this term" icon={Award} tone="purple" />
        </div>

        <div className="grid lg:grid-cols-3 gap-6">
          <Card className="lg:col-span-2">
            <CardHeader>
              <div className="flex items-center gap-2">
                <ClipboardList className="h-4 w-4 text-blue-600" />
                <h2 className="text-sm font-bold text-slate-900">My Tasks Feed</h2>
              </div>
              <Link to="/tasks" className="text-xs font-semibold text-blue-700 hover:underline">Open all →</Link>
            </CardHeader>
            <CardContent className="divide-y divide-slate-100 p-0">
              {tasks.length === 0 ? (
                <p className="p-6 text-xs text-slate-500 text-center">No homework tasks assigned yet.</p>
              ) : (
                tasks.slice(0, 6).map((t: any) => (
                  <div key={t.id} className="p-4 flex items-center justify-between gap-4 hover:bg-slate-50/70">
                    <div className="min-w-0">
                      <div className="flex items-center gap-2">
                        <span className="text-sm font-bold text-slate-900 truncate">{t.title}</span>
                        <Badge tone={t.my_submission ? 'green' : 'amber'}>
                          {t.my_submission ? t.my_submission.status : 'Pending'}
                        </Badge>
                      </div>
                      <p className="text-xs text-slate-500 mt-0.5">
                        {t.subject_name} • Due {formatDate(t.due_date)} • +{t.loop_points_reward} Loop Points
                      </p>
                    </div>
                    <Link to="/tasks">
                      <Button size="sm" variant={t.my_submission ? 'outline' : 'primary'}>
                        {t.my_submission ? 'View' : 'Submit'}
                      </Button>
                    </Link>
                  </div>
                ))
              )}
            </CardContent>
          </Card>

          <div className="space-y-6">
            <Card>
              <CardHeader>
                <div className="flex items-center gap-2">
                  <Bell className="h-4 w-4 text-amber-600" />
                  <h2 className="text-sm font-bold text-slate-900">Circulars & Notices</h2>
                </div>
                <Link to="/notices" className="text-xs font-semibold text-blue-700 hover:underline">All</Link>
              </CardHeader>
              <CardContent className="space-y-3">
                {dash.notices.length === 0 ? (
                  <p className="text-xs text-slate-500">No circulars posted yet.</p>
                ) : (
                  dash.notices.slice(0, 4).map((n: any) => (
                    <div key={n.id} className="rounded-xl border border-slate-100 bg-slate-50/80 p-3">
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-xs font-bold text-slate-900 truncate">{n.title}</span>
                        <Badge tone={n.priority === 'emergency' ? 'red' : n.priority === 'important' ? 'amber' : 'slate'}>
                          {n.priority}
                        </Badge>
                      </div>
                      <p className="text-[11px] text-slate-600 mt-1 line-clamp-2">{n.content}</p>
                    </div>
                  ))
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <div className="flex items-center gap-2">
                  <Trophy className="h-4 w-4 text-emerald-600" />
                  <h2 className="text-sm font-bold text-slate-900">Loop Points Leaderboard</h2>
                </div>
              </CardHeader>
              <CardContent className="space-y-2.5">
                {leaderboard.slice(0, 5).map((entry: any) => (
                  <div key={entry.student_id} className="flex items-center justify-between text-xs">
                    <div className="flex items-center gap-2 min-w-0">
                      <span className="h-5 w-5 rounded-full bg-slate-100 font-bold text-slate-700 flex items-center justify-center text-[10px]">
                        {entry.rank}
                      </span>
                      <span className="font-semibold text-slate-800 truncate">{entry.full_name}</span>
                    </div>
                    <Badge tone="green">{entry.loop_points} pts</Badge>
                  </div>
                ))}
                {leaderboard.length === 0 && <p className="text-xs text-slate-500">No scores recorded yet.</p>}
              </CardContent>
            </Card>
          </div>
        </div>
      </div>
    );
  }

  // Admin / Principal / Teacher / Staff Dashboard
  const trendLabels = dash.attendance_trend.map((d: any) => d.date.slice(5));
  const trendValues = dash.attendance_trend.map((d: any) => (d.rate === null ? 0 : d.rate));

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-extrabold text-slate-900">{dash.school_name} — Overview</h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Academic Year {user?.school?.academic_year} • Isolated Tenant Workspace
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          {['school_admin', 'principal', 'vice_principal', 'teacher'].includes(user?.role || '') && (
            <>
              <Link to="/attendance"><Button size="sm" variant="outline">Mark Attendance</Button></Link>
              <Link to="/tasks"><Button size="sm">Create Task</Button></Link>
            </>
          )}
        </div>
      </div>

      {/* 8 Core KPI Cards */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard label="Total Students" value={m.total_students} sub={`${m.total_classes} active classes`} icon={GraduationCap} tone="blue" />
        <StatCard label="Teachers" value={m.total_teachers} sub={`${m.total_parents} linked parents`} icon={Users} tone="purple" />
        <StatCard label="Attendance Rate" value={`${m.attendance_rate}%`} sub="Campus attendance" icon={UserCheck} tone="green" />
        <StatCard label="Fee Collection" value={formatCurrency(m.fee_collected)} sub={`${formatCurrency(m.fee_pending)} pending`} icon={CreditCard} tone="amber" />
      </div>

      {/* Charts + AI Insights */}
      <div className="grid lg:grid-cols-3 gap-6">
        <Card className="lg:col-span-2">
          <CardHeader>
            <h2 className="text-sm font-bold text-slate-900">7-Day Attendance Velocity (%)</h2>
            <Badge tone="green">{m.attendance_rate}% Avg</Badge>
          </CardHeader>
          <CardContent className="h-64">
            <Line
              data={{
                labels: trendLabels,
                datasets: [
                  {
                    label: 'Attendance %',
                    data: trendValues,
                    borderColor: user?.school?.primary_color || '#1D4ED8',
                    backgroundColor: 'rgba(29, 78, 216, 0.12)',
                    fill: true,
                    tension: 0.35,
                  },
                ],
              }}
              options={{
                responsive: true,
                maintainAspectRatio: false,
                scales: { y: { min: 0, max: 100 } },
                plugins: { legend: { display: false } },
              }}
            />
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <h2 className="text-sm font-bold text-slate-900">Fee Collection Breakdown</h2>
            <Link to="/fees" className="text-xs font-semibold text-blue-700 hover:underline">Manage</Link>
          </CardHeader>
          <CardContent className="h-64 flex items-center justify-center">
            {m.fee_collected + m.fee_pending === 0 ? (
              <p className="text-xs text-slate-500">No fee invoices created yet.</p>
            ) : (
              <Doughnut
                data={{
                  labels: ['Collected', 'Pending'],
                  datasets: [
                    {
                      data: [m.fee_collected, m.fee_pending],
                      backgroundColor: ['#4B7A3F', '#E2E8F0'],
                      borderWidth: 0,
                    },
                  ],
                }}
                options={{ responsive: true, maintainAspectRatio: false }}
              />
            )}
          </CardContent>
        </Card>
      </div>

      {/* AI Insights + Circulars + Upcoming Exams + Recent Activity */}
      <div className="grid lg:grid-cols-3 gap-6">
        <Card>
          <CardHeader>
            <div className="flex items-center gap-2">
              <Sparkles className="h-4 w-4 text-blue-600" />
              <h2 className="text-sm font-bold text-slate-900">AI Insights</h2>
            </div>
            <Link to="/ai-insights" className="text-xs font-semibold text-blue-700 hover:underline">Full Report</Link>
          </CardHeader>
          <CardContent className="space-y-3">
            {!aiInsights ? (
              <p className="text-xs text-slate-500">AI insights are available for enabled plans and academic roles.</p>
            ) : (
              aiInsights.insights.map((ins: any, i: number) => (
                <div key={i} className="rounded-xl border border-slate-100 bg-slate-50 p-3">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-bold text-slate-900">{ins.title}</span>
                    <Badge tone={ins.severity === 'high' ? 'red' : ins.severity === 'medium' ? 'amber' : 'green'}>
                      {ins.severity}
                    </Badge>
                  </div>
                  <p className="text-[11px] text-slate-600 mt-1">{ins.detail}</p>
                </div>
              ))
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <div className="flex items-center gap-2">
              <Calendar className="h-4 w-4 text-emerald-600" />
              <h2 className="text-sm font-bold text-slate-900">Calendar & Upcoming Exams</h2>
            </div>
            <Link to="/academic" className="text-xs font-semibold text-blue-700 hover:underline">Open</Link>
          </CardHeader>
          <CardContent className="space-y-3">
            {dash.upcoming_exams.map((ex: any) => (
              <div key={ex.id} className="flex items-center justify-between text-xs border-b border-slate-100 pb-2">
                <div>
                  <p className="font-bold text-slate-800">{ex.title}</p>
                  <p className="text-[11px] text-slate-500">{ex.exam_date} • {ex.start_time}</p>
                </div>
                <Badge tone="purple">{ex.exam_type}</Badge>
              </div>
            ))}
            {dash.calendar_events.map((ev: any) => (
              <div key={ev.id} className="flex items-center justify-between text-xs border-b border-slate-100 pb-2">
                <div>
                  <p className="font-bold text-slate-800">{ev.title}</p>
                  <p className="text-[11px] text-slate-500">{formatDate(ev.start_date)}</p>
                </div>
                <Badge tone="blue">{ev.event_type}</Badge>
              </div>
            ))}
            {dash.upcoming_exams.length === 0 && dash.calendar_events.length === 0 && (
              <p className="text-xs text-slate-500">No upcoming exams or events scheduled.</p>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <div className="flex items-center gap-2">
              <Bell className="h-4 w-4 text-amber-600" />
              <h2 className="text-sm font-bold text-slate-900">Recent Notices & Activity</h2>
            </div>
          </CardHeader>
          <CardContent className="space-y-3">
            {dash.notices.slice(0, 3).map((n: any) => (
              <div key={n.id} className="rounded-xl bg-slate-50 p-3 border border-slate-100">
                <p className="text-xs font-bold text-slate-900">{n.title}</p>
                <p className="text-[11px] text-slate-500 mt-0.5 line-clamp-2">{n.content}</p>
              </div>
            ))}
            <div className="pt-2 space-y-1.5">
              {dash.recent_activity.slice(0, 4).map((a: any) => (
                <div key={a.id} className="flex items-center justify-between text-[11px] text-slate-500">
                  <span className="truncate">
                    <b className="text-slate-700">{a.actor}</b> • {a.action.replace(/_/g, ' ')}
                  </span>
                  <span>{formatDate(a.created_at)}</span>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}

function SuperAdminHome() {
  const { data: analytics } = useQuery({
    queryKey: ['superadmin-analytics'],
    queryFn: async () => (await api.get('/superadmin/analytics')).data,
  });
  const { data: schools = [] } = useQuery({
    queryKey: ['superadmin-schools'],
    queryFn: async () => (await api.get('/superadmin/schools')).data,
  });

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-extrabold text-slate-900">EduCorner Platform Control Center</h1>
          <p className="text-xs text-slate-500">Multi-tenant school oversight, subscriptions & platform health</p>
        </div>
        <Link to="/superadmin/schools"><Button size="sm">Manage Schools</Button></Link>
      </div>

      <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard label="Registered Schools" value={analytics?.total_schools ?? 0} sub={`${analytics?.active_schools ?? 0} active`} icon={Building2} tone="blue" />
        <StatCard label="Total Platform Users" value={analytics?.total_users ?? 0} sub={`${analytics?.total_students ?? 0} students`} icon={Users} tone="purple" />
        <StatCard label="Estimated MRR" value={formatCurrency(analytics?.estimated_mrr ?? 0)} sub="Recurring subscriptions" icon={CreditCard} tone="green" />
        <StatCard label="Pending Approvals" value={analytics?.pending_schools ?? 0} sub={`${analytics?.suspended_schools ?? 0} suspended`} icon={CheckCircle2} tone="amber" />
      </div>

      <Card>
        <CardHeader>
          <h2 className="text-sm font-bold text-slate-900">Recent School Tenants</h2>
          <Link to="/superadmin/schools" className="text-xs font-semibold text-blue-700 hover:underline">View all →</Link>
        </CardHeader>
        <CardContent className="overflow-x-auto p-0">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 text-slate-500 border-b border-slate-100">
              <tr>
                <th className="px-4 py-3">School</th>
                <th className="px-4 py-3">Code</th>
                <th className="px-4 py-3">Plan</th>
                <th className="px-4 py-3">Users</th>
                <th className="px-4 py-3">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {schools.slice(0, 8).map((s: any) => (
                <tr key={s.id} className="hover:bg-slate-50/70">
                  <td className="px-4 py-3 font-bold text-slate-900">{s.name}</td>
                  <td className="px-4 py-3 font-mono text-slate-600">{s.school_code}</td>
                  <td className="px-4 py-3"><Badge tone="blue">{s.plan_name}</Badge></td>
                  <td className="px-4 py-3">{s.users_count}</td>
                  <td className="px-4 py-3">
                    <Badge tone={s.status === 'active' ? 'green' : s.status === 'suspended' ? 'red' : 'amber'}>{s.status}</Badge>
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
