import React, { useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import {
  Award,
  Bell,
  BookOpen,
  Bot,
  Building2,
  Bus,
  Calendar,
  CheckCircle2,
  ClipboardList,
  CreditCard,
  FileText,
  GraduationCap,
  Home,
  IdCard,
  LayoutDashboard,
  LogOut,
  Mail,
  Menu,
  MessageSquare,
  Send,
  Settings,
  ShieldCheck,
  Sparkles,
  UserCheck,
  Users,
  X,
} from 'lucide-react';
import { api } from '@/api/client';
import { useAuth } from '@/contexts/AuthContext';
import { useWebSocketEvents } from '@/contexts/WebSocketContext';
import { Badge, Button, Input, Select } from '@/components/ui/primitives';
import { cn } from '@/lib/utils';

interface NavItem {
  label: string;
  to: string;
  icon: React.ComponentType<{ className?: string }>;
  roles: string[];
}

const NAV_ITEMS: NavItem[] = [
  { label: 'Dashboard', to: '/dashboard', icon: Home, roles: ['*'] },
  {
    label: 'My Tasks',
    to: '/tasks',
    icon: ClipboardList,
    roles: ['school_admin', 'principal', 'vice_principal', 'teacher', 'student', 'parent'],
  },
  {
    label: 'Attendance',
    to: '/attendance',
    icon: UserCheck,
    roles: ['school_admin', 'principal', 'vice_principal', 'teacher', 'student', 'parent'],
  },
  {
    label: 'Exams & Reports',
    to: '/exams',
    icon: Award,
    roles: ['school_admin', 'principal', 'vice_principal', 'teacher', 'student', 'parent'],
  },
  {
    label: 'Resources',
    to: '/resources',
    icon: BookOpen,
    roles: ['school_admin', 'principal', 'vice_principal', 'teacher', 'student', 'parent'],
  },
  {
    label: 'Timetable & Calendar',
    to: '/academic',
    icon: Calendar,
    roles: ['school_admin', 'principal', 'vice_principal', 'teacher', 'student', 'parent'],
  },
  {
    label: 'Circulars & Alerts',
    to: '/notices',
    icon: Bell,
    roles: ['school_admin', 'principal', 'vice_principal', 'teacher', 'student', 'parent', 'librarian', 'accountant', 'transport_manager', 'receptionist'],
  },
  {
    label: 'Messages',
    to: '/messages',
    icon: MessageSquare,
    roles: ['school_admin', 'principal', 'vice_principal', 'teacher', 'student', 'parent', 'librarian', 'accountant', 'transport_manager', 'receptionist'],
  },
  {
    label: 'Fees & Payments',
    to: '/fees',
    icon: CreditCard,
    roles: ['school_admin', 'principal', 'vice_principal', 'accountant', 'student', 'parent'],
  },
  {
    label: 'AI Insights',
    to: '/ai-insights',
    icon: Sparkles,
    roles: ['school_admin', 'principal', 'vice_principal', 'teacher', 'student', 'parent', 'accountant'],
  },
  {
    label: 'Users & Email Identity',
    to: '/users',
    icon: Mail,
    roles: ['school_admin', 'principal', 'vice_principal'],
  },
  {
    label: 'Library',
    to: '/library',
    icon: FileText,
    roles: ['school_admin', 'principal', 'librarian', 'teacher', 'student'],
  },
  {
    label: 'Transport',
    to: '/transport',
    icon: Bus,
    roles: ['school_admin', 'principal', 'transport_manager', 'parent', 'student'],
  },
  {
    label: 'Front Desk',
    to: '/reception',
    icon: Users,
    roles: ['school_admin', 'principal', 'receptionist'],
  },
  {
    label: 'Digital ID Card',
    to: '/id-card',
    icon: IdCard,
    roles: ['school_admin', 'principal', 'vice_principal', 'teacher', 'student', 'parent', 'librarian', 'accountant', 'transport_manager', 'receptionist'],
  },
  {
    label: 'School Settings & Plan',
    to: '/settings',
    icon: Settings,
    roles: ['school_admin', 'principal'],
  },
  // Super Admin items
  { label: 'Schools Directory', to: '/superadmin/schools', icon: Building2, roles: ['super_admin'] },
  { label: 'Plans & Billing', to: '/superadmin/plans', icon: LayoutDashboard, roles: ['super_admin'] },
  { label: 'Platform Audit Logs', to: '/superadmin/audit', icon: ShieldCheck, roles: ['super_admin'] },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const { user, logout, activeChildId, setActiveChildId } = useAuth();
  const { connected, lastEvent, dismissLastEvent } = useWebSocketEvents();
  const location = useLocation();
  const navigate = useNavigate();
  const qc = useQueryClient();

  const [mobileOpen, setMobileOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [chatOpen, setChatOpen] = useState(false);
  const [chatInput, setChatInput] = useState('');
  const [chatHistory, setChatHistory] = useState<Array<{ role: 'user' | 'bot'; text: string }>>([
    { role: 'bot', text: 'Hi! Ask me about your tasks, attendance, upcoming exams, fees, circulars, or Loop Points.' },
  ]);

  const { data: notifications = [] } = useQuery({
    queryKey: ['notifications'],
    queryFn: async () => (await api.get('/communication/notifications')).data,
    enabled: Boolean(user && user.role !== 'super_admin'),
    refetchInterval: 30000,
  });

  const { data: childrenList = [] } = useQuery({
    queryKey: ['my-children'],
    queryFn: async () => (await api.get('/school/my-children')).data,
    enabled: user?.role === 'parent',
  });

  React.useEffect(() => {
    if (user?.role === 'parent' && childrenList.length > 0 && !activeChildId) {
      setActiveChildId(childrenList[0].student_id);
    }
  }, [user?.role, childrenList, activeChildId]);

  const markReadMut = useMutation({
    mutationFn: () => api.post('/communication/notifications/read-all'),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['notifications'] }),
  });

  const botMut = useMutation({
    mutationFn: async (q: string) => (await api.post('/ai/chatbot', { question: q })).data,
    onSuccess: (res) => {
      setChatHistory((prev) => [...prev, { role: 'bot', text: res.answer }]);
    },
    onError: (err: any) => {
      setChatHistory((prev) => [
        ...prev,
        { role: 'bot', text: err.response?.data?.detail || 'Unable to process AI request on your current plan.' },
      ]);
    },
  });

  const handleSendBot = (e: React.FormEvent) => {
    e.preventDefault();
    if (!chatInput.trim() || botMut.isPending) return;
    const q = chatInput.trim();
    setChatHistory((prev) => [...prev, { role: 'user', text: q }]);
    setChatInput('');
    botMut.mutate(q);
  };

  if (!user) return null;

  const visibleNav = NAV_ITEMS.filter(
    (item) => (item.roles.includes('*') && user.role !== 'super_admin') || item.roles.includes(user.role)
  );
  if (user.role === 'super_admin') {
    visibleNav.unshift({ label: 'Platform Overview', to: '/dashboard', icon: Home, roles: ['super_admin'] });
  }

  const unreadCount = notifications.filter((n: any) => !n.is_read).length;

  const sidebarContent = (
    <div className="flex h-full flex-col bg-white border-r border-slate-200/80">
      <div className="flex items-center gap-3 px-5 py-4 border-b border-slate-100">
        <img src={user.school?.logo_url || '/logo-icon.png'} alt="EduCorner" className="h-9 w-9 rounded-xl object-contain bg-slate-50 p-1 border border-slate-200/60" />
        <div className="min-w-0 flex-1">
          <p className="truncate text-sm font-bold text-slate-900">
            {user.school ? user.school.name : 'EduCorner Cloud'}
          </p>
          <p className="truncate text-[11px] font-medium text-slate-500">
            {user.school ? `${user.school.school_code.toUpperCase()} • ${user.school.academic_year}` : 'Platform Super Admin'}
          </p>
        </div>
      </div>

      <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-1">
        {visibleNav.map((item) => {
          const active = location.pathname === item.to;
          const Icon = item.icon;
          return (
            <Link
              key={item.to}
              to={item.to}
              onClick={() => setMobileOpen(false)}
              className={cn(
                'flex items-center gap-3 rounded-xl px-3.5 py-2.5 text-[13px] font-semibold transition-all',
                active
                  ? 'bg-[var(--brand-primary,#1D4ED8)] text-white shadow-sm'
                  : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
              )}
            >
              <Icon className="h-4 w-4 shrink-0" />
              <span className="truncate">{item.label}</span>
            </Link>
          );
        })}
      </nav>

      <div className="border-t border-slate-100 p-4">
        <div className="flex items-center gap-3 rounded-xl bg-slate-50 p-3 border border-slate-200/60">
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-[var(--brand-secondary,#4B7A3F)] text-xs font-bold text-white">
            {user.full_name.slice(0, 2).toUpperCase()}
          </div>
          <div className="min-w-0 flex-1">
            <p className="truncate text-xs font-bold text-slate-900">{user.full_name}</p>
            <p className="truncate text-[11px] capitalize text-slate-500">{user.role.replace('_', ' ')}</p>
          </div>
          <button
            onClick={() => {
              logout();
              navigate('/login');
            }}
            title="Sign out"
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-200/70 hover:text-red-600"
          >
            <LogOut className="h-4 w-4" />
          </button>
        </div>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen flex bg-[#f4f7fb]">
      {/* Desktop Sidebar */}
      <aside className="hidden lg:block w-64 shrink-0 sticky top-0 h-screen no-print">{sidebarContent}</aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="w-68 bg-white h-full shadow-2xl">{sidebarContent}</div>
          <div className="flex-1 bg-slate-900/40" onClick={() => setMobileOpen(false)} />
        </div>
      )}

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="sticky top-0 z-30 bg-white/90 backdrop-blur-md border-b border-slate-200/80 px-4 lg:px-7 py-3 flex items-center justify-between gap-3 no-print">
          <div className="flex items-center gap-3 min-w-0">
            <button onClick={() => setMobileOpen(true)} className="lg:hidden rounded-lg p-2 text-slate-600 hover:bg-slate-100">
              <Menu className="h-5 w-5" />
            </button>
            <div className="flex items-center gap-2">
              <img src="/logo-icon.png" alt="EduCorner" className="h-6 w-6 object-contain" />
              <span className="font-bold text-slate-800 text-sm hidden sm:inline">EduCorner</span>
              {user.school && (
                <Badge tone="blue" className="hidden md:inline-flex">
                  <GraduationCap className="h-3 w-3" /> {user.school.subscription_plan.replace('_', ' ').toUpperCase()}
                </Badge>
              )}
            </div>
          </div>

          <div className="flex items-center gap-2.5">
            {user.role === 'parent' && childrenList.length > 0 && (
              <Select
                className="w-44 py-1.5 text-xs"
                value={activeChildId || ''}
                onChange={(e) => setActiveChildId(e.target.value)}
              >
                {childrenList.map((ch: any) => (
                  <option key={ch.student_id} value={ch.student_id}>
                    Child: {ch.full_name} ({ch.class_name})
                  </option>
                ))}
              </Select>
            )}

            {user.school_id && (
              <span
                title={connected ? 'Live updates connected' : 'Reconnecting live channel'}
                className={cn(
                  'hidden sm:inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[11px] font-medium',
                  connected ? 'bg-emerald-50 text-emerald-700' : 'bg-slate-100 text-slate-500'
                )}
              >
                <span className={cn('h-1.5 w-1.5 rounded-full', connected ? 'bg-emerald-500' : 'bg-slate-400')} />
                {connected ? 'Live' : 'Sync'}
              </span>
            )}

            {user.school_id && (
              <div className="relative">
                <button
                  onClick={() => setNotifOpen(!notifOpen)}
                  className="relative rounded-xl border border-slate-200 bg-white p-2 text-slate-600 hover:bg-slate-50"
                >
                  <Bell className="h-4 w-4" />
                  {unreadCount > 0 && (
                    <span className="absolute -top-1 -right-1 flex h-4 min-w-[16px] items-center justify-center rounded-full bg-red-600 px-1 text-[10px] font-bold text-white">
                      {unreadCount}
                    </span>
                  )}
                </button>
                {notifOpen && (
                  <div className="absolute right-0 mt-2 w-80 rounded-2xl border border-slate-200 bg-white shadow-xl z-40 overflow-hidden">
                    <div className="flex items-center justify-between px-4 py-3 border-b border-slate-100">
                      <span className="text-xs font-bold text-slate-800">Notifications</span>
                      <button
                        onClick={() => markReadMut.mutate()}
                        className="text-xs font-semibold text-blue-600 hover:underline"
                      >
                        Mark all read
                      </button>
                    </div>
                    <div className="max-h-72 overflow-y-auto divide-y divide-slate-100">
                      {notifications.length === 0 ? (
                        <p className="p-4 text-xs text-slate-500 text-center">No notifications yet.</p>
                      ) : (
                        notifications.map((n: any) => (
                          <div
                            key={n.id}
                            onClick={() => {
                              setNotifOpen(false);
                              if (n.link_url) navigate(n.link_url);
                            }}
                            className={cn('p-3 cursor-pointer hover:bg-slate-50', !n.is_read && 'bg-blue-50/40')}
                          >
                            <p className="text-xs font-semibold text-slate-800">{n.title}</p>
                            <p className="text-[11px] text-slate-500 mt-0.5 line-clamp-2">{n.body}</p>
                          </div>
                        ))
                      )}
                    </div>
                  </div>
                )}
              </div>
            )}

            {user.school_id && (
              <Button size="sm" variant="outline" onClick={() => setChatOpen(true)}>
                <Bot className="h-4 w-4 text-[var(--brand-primary,#1D4ED8)]" />
                <span className="hidden sm:inline">AI Assistant</span>
              </Button>
            )}
          </div>
        </header>

        {lastEvent && (
          <div className="mx-4 lg:mx-7 mt-3 flex items-center justify-between gap-3 rounded-xl border border-blue-200 bg-blue-50 px-4 py-2.5 text-xs text-blue-900 no-print">
            <div className="flex items-center gap-2">
              <CheckCircle2 className="h-4 w-4 text-blue-600 shrink-0" />
              <span>
                <b>{lastEvent.title || lastEvent.sender_name || 'Live Update'}:</b> {lastEvent.body || 'New activity received'}
              </span>
            </div>
            <button onClick={dismissLastEvent} className="text-blue-700 hover:text-blue-900">
              <X className="h-4 w-4" />
            </button>
          </div>
        )}

        <main className="flex-1 p-4 lg:p-7 max-w-[1400px] w-full mx-auto">{children}</main>
      </div>

      {/* Slide-over AI Chatbot Drawer */}
      {chatOpen && (
        <div className="fixed inset-0 z-50 flex justify-end bg-slate-900/30 backdrop-blur-xs no-print">
          <div className="w-full max-w-md bg-white h-full shadow-2xl flex flex-col border-l border-slate-200">
            <div className="flex items-center justify-between px-5 py-4 border-b border-slate-100">
              <div className="flex items-center gap-2.5">
                <div className="h-8 w-8 rounded-xl bg-blue-50 text-blue-600 flex items-center justify-center">
                  <Sparkles className="h-4 w-4" />
                </div>
                <div>
                  <h3 className="text-sm font-bold text-slate-900">EduCorner AI Assistant</h3>
                  <p className="text-[11px] text-slate-500">Scoped to {user.school?.name}</p>
                </div>
              </div>
              <button onClick={() => setChatOpen(false)} className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100">
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="flex-1 overflow-y-auto p-4 space-y-3 bg-slate-50/50">
              {chatHistory.map((m, i) => (
                <div key={i} className={cn('flex', m.role === 'user' ? 'justify-end' : 'justify-start')}>
                  <div
                    className={cn(
                      'max-w-[85%] rounded-2xl px-3.5 py-2.5 text-xs leading-relaxed whitespace-pre-wrap',
                      m.role === 'user'
                        ? 'bg-[var(--brand-primary,#1D4ED8)] text-white'
                        : 'bg-white border border-slate-200 text-slate-800'
                    )}
                  >
                    {m.text}
                  </div>
                </div>
              ))}
              {botMut.isPending && (
                <div className="text-xs text-slate-400 italic">Thinking...</div>
              )}
            </div>
            <form onSubmit={handleSendBot} className="p-3 border-t border-slate-100 flex gap-2 bg-white">
              <Input
                value={chatInput}
                onChange={(e) => setChatInput(e.target.value)}
                placeholder="Ask about homework, fees, attendance..."
              />
              <Button type="submit" disabled={botMut.isPending}>
                <Send className="h-4 w-4" />
              </Button>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
