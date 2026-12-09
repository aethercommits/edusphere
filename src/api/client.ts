// Pure static in-browser EduCorner data & auth engine (localStorage-backed, zero backend required)

const DB_KEY = 'educorner_static_db_v1';

interface StaticDB {
  superadminInitialized: boolean;
  plans: any[];
  schools: any[];
  users: any[];
  classes: any[];
  subjects: any[];
  students: any[];
  tasks: any[];
  submissions: any[];
  attendance: any[];
  exams: any[];
  marks: any[];
  certificates: any[];
  timetable: any[];
  calendar: any[];
  resources: any[];
  notices: any[];
  messages: any[];
  notifications: any[];
  fees: any[];
  payments: any[];
  libraryBooks: any[];
  libraryIssues: any[];
  transportRoutes: any[];
  transportAssignments: any[];
  visitors: any[];
  inquiries: any[];
  auditLogs: any[];
}

function defaultPlans() {
  return [
    { id: 'plan_free', slug: 'free_trial', name: 'Free Trial', description: '14-day starter workspace', price_monthly: 0, price_yearly: 0, max_students: 100, max_teachers: 15, storage_limit_mb: 1024, ai_enabled: true, custom_domain_enabled: false, max_email_accounts: 120, advanced_analytics: false, features: ['Up to 100 Students', 'Loop Learning Portals', 'AI Insights'] },
    { id: 'plan_basic', slug: 'basic', name: 'Basic', description: 'Essential digital campus', price_monthly: 99, price_yearly: 990, max_students: 500, max_teachers: 50, storage_limit_mb: 10240, ai_enabled: false, custom_domain_enabled: false, max_email_accounts: 600, advanced_analytics: false, features: ['Up to 500 Students', 'Attendance & Report Cards'] },
    { id: 'plan_pro', slug: 'professional', name: 'Professional', description: 'Complete campus suite + AI', price_monthly: 249, price_yearly: 2490, max_students: 2500, max_teachers: 250, storage_limit_mb: 51200, ai_enabled: true, custom_domain_enabled: true, max_email_accounts: 3000, advanced_analytics: true, features: ['Up to 2,500 Students', 'Custom Domain', 'Full AI Analytics'] },
    { id: 'plan_ent', slug: 'enterprise', name: 'Enterprise', description: 'Unlimited scale & SLA', price_monthly: 599, price_yearly: 5990, max_students: 25000, max_teachers: 2500, storage_limit_mb: 512000, ai_enabled: true, custom_domain_enabled: true, max_email_accounts: 30000, advanced_analytics: true, features: ['Up to 25,000 Students', 'Enterprise AI & Governance'] },
  ];
}

function loadDB(): StaticDB {
  try {
    const raw = localStorage.getItem(DB_KEY);
    if (raw) return JSON.parse(raw);
  } catch {
    // ignore
  }
  const init: StaticDB = {
    superadminInitialized: false,
    plans: defaultPlans(),
    schools: [],
    users: [],
    classes: [],
    subjects: [],
    students: [],
    tasks: [],
    submissions: [],
    attendance: [],
    exams: [],
    marks: [],
    certificates: [],
    timetable: [],
    calendar: [],
    resources: [],
    notices: [],
    messages: [],
    notifications: [],
    fees: [],
    payments: [],
    libraryBooks: [],
    libraryIssues: [],
    transportRoutes: [],
    transportAssignments: [],
    visitors: [],
    inquiries: [],
    auditLogs: [],
  };
  saveDB(init);
  return init;
}

function saveDB(db: StaticDB) {
  localStorage.setItem(DB_KEY, JSON.stringify(db));
}

function uid(prefix = 'id') {
  return `${prefix}_${Math.random().toString(36).slice(2, 10)}${Date.now().toString(36).slice(-4)}`;
}

function currentUser(db: StaticDB) {
  const token = localStorage.getItem('educorner_access_token');
  if (!token) return null;
  return db.users.find((u) => u.id === token) || null;
}

function serializeUser(db: StaticDB, u: any) {
  const school = u.school_id ? db.schools.find((s) => s.id === u.school_id) : null;
  const plan = school ? db.plans.find((p) => p.slug === school.subscription_plan) : null;
  return {
    ...u,
    school: school
      ? {
          ...school,
          ai_enabled: plan ? plan.ai_enabled : true,
          custom_domain_enabled: plan ? plan.custom_domain_enabled : false,
        }
      : null,
  };
}

function fail(status: number, detail: string): never {
  const err: any = new Error(detail);
  err.response = { status, data: { detail } };
  throw err;
}

function ok(data: any) {
  return Promise.resolve({ data });
}

export const API_BASE = '';

export const api = {
  async get(url: string, config?: { params?: Record<string, any> }) {
    const db = loadDB();
    const u = currentUser(db);
    const params = config?.params || {};

    if (url === '/auth/bootstrap-status') {
      return ok({ initialized: db.superadminInitialized, oauth_google_enabled: false, oauth_microsoft_enabled: false, plans: db.plans });
    }
    if (url.startsWith('/auth/school-lookup/')) {
      const code = url.split('/').pop()?.toLowerCase();
      const s = db.schools.find((x) => x.school_code === code);
      if (!s) fail(404, 'School code not found');
      return ok(s);
    }
    if (url === '/auth/me') {
      if (!u) fail(401, 'Not authenticated');
      return ok(serializeUser(db, u));
    }
    if (!u) fail(401, 'Authentication required');

    const sid = u.school_id;
    if (url === '/school/dashboard') {
      const school = db.schools.find((s) => s.id === sid);
      const students = db.students.filter((s) => s.school_id === sid);
      const teachers = db.users.filter((x) => x.school_id === sid && x.role === 'teacher');
      const parents = db.users.filter((x) => x.school_id === sid && x.role === 'parent');
      const classes = db.classes.filter((c) => c.school_id === sid);
      const fees = db.fees.filter((f) => f.school_id === sid);
      const collected = fees.reduce((a, b) => a + (b.paid_amount || 0), 0);
      const pending = fees.reduce((a, b) => a + Math.max(0, b.amount - (b.paid_amount || 0)), 0);
      return ok({
        school_name: school?.name || 'EduCorner',
        metrics: {
          total_students: students.length,
          total_teachers: teachers.length,
          total_parents: parents.length,
          total_classes: classes.length,
          attendance_rate: 100,
          upcoming_exams_count: db.exams.filter((e) => e.school_id === sid).length,
          fee_collected: collected,
          fee_pending: pending,
          total_revenue: collected,
          published_tasks: db.tasks.filter((t) => t.school_id === sid).length,
        },
        attendance_trend: Array.from({ length: 7 }, (_, i) => ({
          date: new Date(Date.now() - (6 - i) * 86400000).toISOString().slice(0, 10),
          rate: 100,
          count: 0,
        })),
        upcoming_exams: db.exams.filter((e) => e.school_id === sid).slice(0, 5),
        notices: db.notices.filter((n) => n.school_id === sid).slice(0, 6),
        calendar_events: db.calendar.filter((c) => c.school_id === sid).slice(0, 6),
        recent_activity: db.auditLogs.filter((a) => a.school_id === sid).slice(0, 8),
        recent_payments: db.payments.filter((p) => p.school_id === sid).slice(0, 6),
      });
    }
    if (url === '/school/branding') return ok(db.schools.find((s) => s.id === sid));
    if (url === '/school/users') {
      let list = db.users.filter((x) => x.school_id === sid);
      if (params.role) list = list.filter((x) => x.role === params.role);
      return ok(list);
    }
    if (url === '/school/my-children') return ok([]);
    if (url === '/school/audit-logs') return ok(db.auditLogs.filter((a) => a.school_id === sid));
    if (url === '/academic/classes') return ok(db.classes.filter((c) => c.school_id === sid));
    if (url === '/academic/subjects') return ok(db.subjects.filter((s) => s.school_id === sid));
    if (url === '/academic/students') return ok(db.students.filter((s) => s.school_id === sid));
    if (url === '/academic/timetable') return ok(db.timetable.filter((t) => t.school_id === sid));
    if (url === '/academic/calendar') return ok(db.calendar.filter((c) => c.school_id === sid));
    if (url === '/academic/resources') return ok(db.resources.filter((r) => r.school_id === sid));
    if (url === '/academic/digital-id') {
      const school = db.schools.find((s) => s.id === sid);
      return ok({
        card_code: `EDU-${(school?.school_code || 'EDU').toUpperCase()}-${u.username.toUpperCase()}`,
        full_name: u.full_name,
        role: u.role,
        email: u.email,
        school_name: school?.name || 'EduCorner',
        school_code: school?.school_code || 'educorner',
        school_logo: school?.logo_url || '',
        primary_color: school?.primary_color || '#1D4ED8',
        secondary_color: school?.secondary_color || '#4B7A3F',
        academic_year: school?.academic_year || '2026-2027',
        guardian_phone: u.phone || 'Verified',
      });
    }
    if (url === '/homework/tasks') return ok(db.tasks.filter((t) => t.school_id === sid));
    if (url.startsWith('/homework/tasks/') && url.endsWith('/submissions')) {
      const hwId = url.split('/')[3];
      return ok(db.submissions.filter((s) => s.school_id === sid && s.homework_id === hwId));
    }
    if (url === '/homework/leaderboard') {
      return ok(
        db.students
          .filter((s) => s.school_id === sid)
          .sort((a, b) => (b.loop_points || 0) - (a.loop_points || 0))
          .map((s, idx) => ({ rank: idx + 1, student_id: s.id, full_name: s.full_name, class_name: s.class_name || 'Unassigned', loop_points: s.loop_points || 0 }))
      );
    }
    if (url === '/attendance/class-sheet') {
      return ok(
        db.students
          .filter((s) => s.school_id === sid && (!params.class_id || s.class_id === params.class_id))
          .map((s) => ({ student_id: s.id, full_name: s.full_name, admission_number: s.admission_number, status: 'present', remarks: '' }))
      );
    }
    if (url === '/attendance/records') {
      const recs = db.attendance.filter((a) => a.school_id === sid);
      const present = recs.filter((r) => r.status === 'present').length;
      const absent = recs.filter((r) => r.status === 'absent').length;
      const late = recs.filter((r) => r.status === 'late').length;
      return ok({
        summary: { total: recs.length, present, absent, late, rate: recs.length ? Math.round(((present + late) / recs.length) * 1000) / 10 : 100 },
        records: recs,
      });
    }
    if (url === '/exams') return ok(db.exams.filter((e) => e.school_id === sid));
    if (url === '/exams/certificates') return ok(db.certificates.filter((c) => c.school_id === sid));
    if (url.startsWith('/exams/report-card/')) {
      const stId = url.split('/').pop();
      const st = db.students.find((s) => s.id === stId && s.school_id === sid);
      const school = db.schools.find((s) => s.id === sid);
      return ok({
        school: school || { name: 'EduCorner', academic_year: '2026-2027', principal_name: 'Principal' },
        student: st || { full_name: u.full_name, admission_number: 'N/A', class_name: 'N/A', loop_points: 0 },
        overall_obtained: 0,
        overall_max: 0,
        overall_percentage: 0,
        overall_grade: 'N/A',
        subjects: [],
      });
    }
    if (url === '/communication/notices') return ok(db.notices.filter((n) => n.school_id === sid));
    if (url === '/communication/contacts') return ok(db.users.filter((x) => x.school_id === sid && x.id !== u.id));
    if (url === '/communication/messages') {
      return ok(db.messages.filter((m) => m.school_id === sid && ((m.sender_id === u.id && m.recipient_id === params.peer_id) || (m.sender_id === params.peer_id && m.recipient_id === u.id))));
    }
    if (url === '/communication/notifications') return ok(db.notifications.filter((n) => n.school_id === sid && n.user_id === u.id));
    if (url === '/fees') return ok(db.fees.filter((f) => f.school_id === sid));
    if (url === '/fees/payments') return ok(db.payments.filter((p) => p.school_id === sid));
    if (url === '/fees/subscription') {
      const school = db.schools.find((s) => s.id === sid);
      return ok({
        current_plan: school?.subscription_plan || 'free_trial',
        usage: { students: db.students.filter((s) => s.school_id === sid).length, teachers: db.users.filter((x) => x.school_id === sid && x.role === 'teacher').length },
        available_plans: db.plans,
      });
    }
    if (url === '/ai/insights') {
      const school = db.schools.find((s) => s.id === sid);
      return ok({
        school_name: school?.name || '',
        attendance_risks: [],
        insights: [{ severity: 'positive', title: 'Workspace Healthy', detail: 'All campus modules are operating cleanly.' }],
      });
    }
    if (url.startsWith('/ai/student-analysis/')) {
      return ok({
        progress_summary: 'Student is on track across assigned coursework.',
        attendance_rate: 100,
        homework_completion_rate: 100,
        overall_average: null,
        loop_points: 0,
        subject_breakdown: [],
        recommendations: ['Complete upcoming tasks to earn Loop Points.'],
      });
    }
    if (url === '/campus/library/books') return ok(db.libraryBooks.filter((b) => b.school_id === sid));
    if (url === '/campus/library/issues') return ok(db.libraryIssues.filter((i) => i.school_id === sid));
    if (url === '/campus/transport/routes') return ok(db.transportRoutes.filter((r) => r.school_id === sid));
    if (url === '/campus/transport/assignments') return ok(db.transportAssignments.filter((a) => a.school_id === sid));
    if (url === '/campus/reception/visitors') return ok(db.visitors.filter((v) => v.school_id === sid));
    if (url === '/campus/reception/inquiries') return ok(db.inquiries.filter((q) => q.school_id === sid));
    if (url === '/superadmin/analytics') {
      return ok({
        total_schools: db.schools.length,
        active_schools: db.schools.filter((s) => s.status === 'active').length,
        pending_schools: db.schools.filter((s) => s.status !== 'active').length,
        suspended_schools: db.schools.filter((s) => s.status === 'suspended').length,
        total_users: db.users.filter((x) => x.role !== 'super_admin').length,
        total_students: db.students.length,
        estimated_mrr: 0,
      });
    }
    if (url === '/superadmin/schools') return ok(db.schools);
    if (url === '/superadmin/plans') return ok(db.plans);
    if (url === '/superadmin/audit-logs') return ok(db.auditLogs);

    return ok([]);
  },

  async post(url: string, body?: any) {
    const db = loadDB();
    const u = currentUser(db);

    if (url === '/auth/bootstrap-superadmin') {
      if (db.superadminInitialized) fail(409, 'Super Admin already initialized');
      const sa = {
        id: uid('usr'),
        school_id: null,
        username: 'superadmin',
        email: body.email.toLowerCase(),
        password: body.password,
        full_name: body.full_name,
        role: 'super_admin',
        phone: '',
        avatar_url: '',
        is_active: true,
      };
      db.users.push(sa);
      db.superadminInitialized = true;
      saveDB(db);
      return ok({ message: 'Created' });
    }

    if (url === '/auth/register-school') {
      const code = body.school_code.toLowerCase();
      if (db.schools.some((s) => s.school_code === code)) fail(409, 'School code already taken');
      const schoolId = uid('sch');
      const vToken = uid('ver');
      const defaultDomain = `${code}.educorner.app`;
      const adminEmail = `admin@${defaultDomain}`;
      const school = {
        id: schoolId,
        school_code: code,
        name: body.school_name,
        logo_url: body.logo_url || '',
        primary_color: '#1D4ED8',
        secondary_color: '#4B7A3F',
        principal_name: body.principal_name,
        admin_name: body.admin_name,
        email: body.email,
        academic_year: '2026-2027',
        default_email_domain: defaultDomain,
        subscription_plan: body.subscription_plan_slug || 'free_trial',
        status: 'pending_verification',
        verification_token: vToken,
        city: body.city,
        country: body.country,
        users_count: 1,
        students_count: 0,
        teachers_count: 0,
      };
      const adminUser = {
        id: uid('usr'),
        school_id: schoolId,
        username: 'admin',
        email: adminEmail,
        personal_email: body.email,
        password: body.password,
        full_name: body.admin_name,
        role: 'school_admin',
        phone: body.mobile || '',
        avatar_url: '',
        is_active: true,
      };
      db.schools.push(school);
      db.users.push(adminUser);
      saveDB(db);
      return ok({
        school_id: schoolId,
        school_code: code,
        official_admin_email: adminEmail,
        status: 'pending_verification',
        verification_token: vToken,
      });
    }

    if (url === '/auth/verify-school') {
      const s = db.schools.find((x) => x.verification_token === body.token);
      if (!s) fail(400, 'Invalid verification token');
      s.status = 'active';
      s.verification_token = null;
      const adm = db.users.find((x) => x.school_id === s.id && x.role === 'school_admin');
      saveDB(db);
      return ok({ school_id: s.id, status: 'active', official_admin_email: adm?.email || '' });
    }

    if (url === '/auth/login') {
      let found: any = null;
      if (body.school_code && body.username) {
        const s = db.schools.find((x) => x.school_code === body.school_code.toLowerCase());
        if (!s) fail(401, 'Invalid school code or credentials');
        found = db.users.find((x) => x.school_id === s.id && (x.username === body.username.toLowerCase() || x.email === body.username.toLowerCase()));
      } else {
        found = db.users.find((x) => x.email === body.email?.toLowerCase());
      }
      if (!found || found.password !== body.password) fail(401, 'Invalid credentials');
      if (!found.is_active) fail(403, 'Account disabled');
      if (found.school_id) {
        const s = db.schools.find((x) => x.id === found.school_id);
        if (s?.status !== 'active') fail(403, 'Please verify your school before signing in');
      }
      return ok({
        access_token: found.id,
        refresh_token: found.id,
        csrf_token: 'static-csrf',
        user: serializeUser(db, found),
      });
    }

    if (!u) fail(401, 'Authentication required');
    const sid = u.school_id;

    if (url === '/school/users') {
      const s = db.schools.find((x) => x.id === sid);
      const email = `${body.username.toLowerCase()}@${s.default_email_domain}`;
      if (db.users.some((x) => x.email === email)) fail(400, 'Email already exists');
      const nu = { id: uid('usr'), school_id: sid, username: body.username.toLowerCase(), email, full_name: body.full_name, role: body.role, password: body.password, phone: body.phone || '', is_active: true };
      db.users.push(nu);
      if (body.role === 'student') {
        const cls = db.classes.find((c) => c.id === body.class_id);
        db.students.push({ id: uid('stu'), school_id: sid, user_id: nu.id, full_name: nu.full_name, email, admission_number: body.id_number || `ADM-${nu.username.toUpperCase()}`, class_id: body.class_id || null, class_name: cls ? `${cls.name} ${cls.section}` : 'Unassigned', loop_points: 0 });
      }
      saveDB(db);
      return ok({ user_id: nu.id, email });
    }
    if (url === '/academic/classes') {
      const cls = { id: uid('cls'), school_id: sid, ...body, students_count: 0 };
      db.classes.push(cls);
      saveDB(db);
      return ok(cls);
    }
    if (url === '/academic/subjects') {
      const subj = { id: uid('sub'), school_id: sid, ...body };
      db.subjects.push(subj);
      saveDB(db);
      return ok(subj);
    }
    if (url === '/academic/timetable') {
      const slot = { id: uid('tt'), school_id: sid, ...body };
      db.timetable.push(slot);
      saveDB(db);
      return ok(slot);
    }
    if (url === '/academic/calendar') {
      const ev = { id: uid('ev'), school_id: sid, ...body };
      db.calendar.push(ev);
      saveDB(db);
      return ok(ev);
    }
    if (url === '/communication/notices') {
      const n = { id: uid('not'), school_id: sid, author_name: u.full_name, created_at: new Date().toISOString(), ...body };
      db.notices.unshift(n);
      saveDB(db);
      return ok(n);
    }
    if (url === '/communication/messages') {
      const m = { id: uid('msg'), school_id: sid, sender_id: u.id, recipient_id: body.recipient_id, body: body.body, created_at: new Date().toISOString() };
      db.messages.push(m);
      saveDB(db);
      return ok(m);
    }
    if (url === '/ai/chatbot') {
      return ok({ answer: `Hi ${u.full_name}! You are signed in to EduCorner. All your tasks, attendance, exams, fees, and notices are synced locally in your browser.`, sources: ['EduCorner Assistant'] });
    }
    if (url === '/attendance/mark') {
      (body.entries || []).forEach((e: any) => {
        const st = db.students.find((s) => s.id === e.student_id);
        db.attendance.unshift({ id: uid('att'), school_id: sid, student_id: e.student_id, student_name: st?.full_name || '', date: body.date, status: e.status, remarks: e.remarks || '' });
      });
      saveDB(db);
      return ok({ marked_count: (body.entries || []).length, date: body.date });
    }
    if (url === '/exams') {
      const ex = { id: uid('ex'), school_id: sid, ...body };
      db.exams.push(ex);
      saveDB(db);
      return ok(ex);
    }
    if (url === '/fees') {
      const f = { id: uid('fee'), school_id: sid, paid_amount: 0, balance: body.amount, status: 'pending', ...body };
      db.fees.push(f);
      saveDB(db);
      return ok({ created_count: 1, fee_ids: [f.id] });
    }
    return ok({ ok: true });
  },

  async put(url: string, body?: any) {
    const db = loadDB();
    const u = currentUser(db);
    if (!u) fail(401, 'Not authenticated');
    if (url === '/school/branding') {
      const s = db.schools.find((x) => x.id === u.school_id);
      if (s) Object.assign(s, body);
      saveDB(db);
      return ok(s);
    }
    return ok({ ok: true });
  },

  async delete(_url: string) {
    return ok({ deleted: true });
  },
};
