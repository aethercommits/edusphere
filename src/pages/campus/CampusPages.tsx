import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { BookOpen, Bus, Printer, UserCheck, Users } from 'lucide-react';
import { api } from '@/api/client';
import { useAuth } from '@/contexts/AuthContext';
import { Badge, Button, Card, CardContent, CardHeader, Input, Select } from '@/components/ui/primitives';

export function LibraryPage() {
  const { user } = useAuth();
  const qc = useQueryClient();
  const canManage = ['school_admin', 'principal', 'librarian'].includes(user?.role || '');
  const [bookForm, setBookForm] = useState({ title: '', author: '', isbn: '', category: 'General', total_copies: '5', shelf_location: '' });
  const [issueForm, setIssueForm] = useState({ book_id: '', borrower_user_id: '', due_date: '' });

  const { data: books = [] } = useQuery({ queryKey: ['library-books'], queryFn: async () => (await api.get('/campus/library/books')).data });
  const { data: issues = [] } = useQuery({ queryKey: ['library-issues'], queryFn: async () => (await api.get('/campus/library/issues')).data });
  const { data: users = [] } = useQuery({ queryKey: ['school-users'], queryFn: async () => (await api.get('/school/users')).data, enabled: canManage });

  const addBookMut = useMutation({
    mutationFn: () => api.post('/campus/library/books', { ...bookForm, total_copies: Number(bookForm.total_copies) }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['library-books'] }); setBookForm({ title: '', author: '', isbn: '', category: 'General', total_copies: '5', shelf_location: '' }); },
  });
  const issueMut = useMutation({
    mutationFn: () => api.post('/campus/library/issues', issueForm),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['library-books'] }); qc.invalidateQueries({ queryKey: ['library-issues'] }); },
  });
  const returnMut = useMutation({
    mutationFn: (id: string) => api.post(`/campus/library/issues/${id}/return`),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['library-books'] }); qc.invalidateQueries({ queryKey: ['library-issues'] }); },
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-extrabold text-slate-900">Campus Library</h1>
        <p className="text-xs text-slate-500">Book catalog, borrowing circulation & overdue tracking</p>
      </div>

      {canManage && (
        <div className="grid lg:grid-cols-2 gap-6">
          <Card className="p-5">
            <h3 className="text-sm font-bold text-slate-900 mb-3">Add Book to Catalog</h3>
            <form onSubmit={(e) => { e.preventDefault(); addBookMut.mutate(); }} className="grid grid-cols-2 gap-3">
              <Input required placeholder="Title" value={bookForm.title} onChange={(e) => setBookForm({ ...bookForm, title: e.target.value })} />
              <Input required placeholder="Author" value={bookForm.author} onChange={(e) => setBookForm({ ...bookForm, author: e.target.value })} />
              <Input placeholder="ISBN" value={bookForm.isbn} onChange={(e) => setBookForm({ ...bookForm, isbn: e.target.value })} />
              <Input type="number" min={1} placeholder="Copies" value={bookForm.total_copies} onChange={(e) => setBookForm({ ...bookForm, total_copies: e.target.value })} />
              <Button type="submit" className="col-span-2">Add Book</Button>
            </form>
          </Card>

          <Card className="p-5">
            <h3 className="text-sm font-bold text-slate-900 mb-3">Issue Book</h3>
            <form onSubmit={(e) => { e.preventDefault(); issueMut.mutate(); }} className="space-y-3">
              <Select required value={issueForm.book_id} onChange={(e) => setIssueForm({ ...issueForm, book_id: e.target.value })}>
                <option value="">Select Book</option>
                {books.filter((b: any) => b.available_copies > 0).map((b: any) => (
                  <option key={b.id} value={b.id}>{b.title} ({b.available_copies} avail)</option>
                ))}
              </Select>
              <Select required value={issueForm.borrower_user_id} onChange={(e) => setIssueForm({ ...issueForm, borrower_user_id: e.target.value })}>
                <option value="">Select Borrower</option>
                {users.map((u: any) => <option key={u.id} value={u.id}>{u.full_name} ({u.role})</option>)}
              </Select>
              <Input type="date" required value={issueForm.due_date} onChange={(e) => setIssueForm({ ...issueForm, due_date: e.target.value })} />
              <Button type="submit" className="w-full">Issue Book</Button>
            </form>
          </Card>
        </div>
      )}

      <div className="grid lg:grid-cols-2 gap-6">
        <Card>
          <CardHeader><div className="flex items-center gap-2"><BookOpen className="h-4 w-4 text-blue-600" /><h2 className="text-sm font-bold">Catalog ({books.length})</h2></div></CardHeader>
          <CardContent className="divide-y divide-slate-100 p-0">
            {books.map((b: any) => (
              <div key={b.id} className="p-4 flex justify-between text-xs">
                <div><p className="font-bold text-slate-900">{b.title}</p><p className="text-slate-500">{b.author} {b.isbn && `• ${b.isbn}`}</p></div>
                <Badge tone={b.available_copies > 0 ? 'green' : 'red'}>{b.available_copies}/{b.total_copies} avail</Badge>
              </div>
            ))}
          </CardContent>
        </Card>

        <Card>
          <CardHeader><h2 className="text-sm font-bold">Active & Past Loans</h2></CardHeader>
          <CardContent className="divide-y divide-slate-100 p-0">
            {issues.map((i: any) => (
              <div key={i.id} className="p-4 flex items-center justify-between text-xs">
                <div>
                  <p className="font-bold text-slate-900">{i.book_title}</p>
                  <p className="text-slate-500">{i.borrower_name} • Due {i.due_date}</p>
                </div>
                <div className="flex items-center gap-2">
                  <Badge tone={i.status === 'returned' ? 'green' : 'amber'}>{i.status}</Badge>
                  {canManage && i.status !== 'returned' && (
                    <Button size="sm" variant="outline" onClick={() => returnMut.mutate(i.id)}>Return</Button>
                  )}
                </div>
              </div>
            ))}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}

export function TransportPage() {
  const { user } = useAuth();
  const qc = useQueryClient();
  const canManage = ['school_admin', 'principal', 'transport_manager'].includes(user?.role || '');
  const [routeForm, setRouteForm] = useState({ route_name: '', vehicle_number: '', driver_name: '', driver_phone: '', stops_summary: '', capacity: '40' });
  const [assignForm, setAssignForm] = useState({ route_id: '', student_id: '', pickup_stop: '', pickup_time: '07:30' });

  const { data: routes = [] } = useQuery({ queryKey: ['transport-routes'], queryFn: async () => (await api.get('/campus/transport/routes')).data });
  const { data: assignments = [] } = useQuery({ queryKey: ['transport-assigns'], queryFn: async () => (await api.get('/campus/transport/assignments')).data });
  const { data: students = [] } = useQuery({ queryKey: ['students'], queryFn: async () => (await api.get('/academic/students')).data, enabled: canManage });

  const addRouteMut = useMutation({
    mutationFn: () => api.post('/campus/transport/routes', { ...routeForm, capacity: Number(routeForm.capacity) }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['transport-routes'] }); setRouteForm({ route_name: '', vehicle_number: '', driver_name: '', driver_phone: '', stops_summary: '', capacity: '40' }); },
  });
  const assignMut = useMutation({
    mutationFn: () => api.post('/campus/transport/assignments', assignForm),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['transport-assigns', 'transport-routes'] }),
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-extrabold text-slate-900">Campus Transport & Fleet</h1>
        <p className="text-xs text-slate-500">Bus routes, drivers, vehicle capacities & student pickup assignments</p>
      </div>

      {canManage && (
        <div className="grid lg:grid-cols-2 gap-6">
          <Card className="p-5">
            <h3 className="text-sm font-bold mb-3">Create Route</h3>
            <form onSubmit={(e) => { e.preventDefault(); addRouteMut.mutate(); }} className="grid grid-cols-2 gap-3">
              <Input required placeholder="Route Name" value={routeForm.route_name} onChange={(e) => setRouteForm({ ...routeForm, route_name: e.target.value })} />
              <Input required placeholder="Vehicle #" value={routeForm.vehicle_number} onChange={(e) => setRouteForm({ ...routeForm, vehicle_number: e.target.value })} />
              <Input required placeholder="Driver Name" value={routeForm.driver_name} onChange={(e) => setRouteForm({ ...routeForm, driver_name: e.target.value })} />
              <Input required placeholder="Driver Phone" value={routeForm.driver_phone} onChange={(e) => setRouteForm({ ...routeForm, driver_phone: e.target.value })} />
              <Input className="col-span-2" placeholder="Stops Summary" value={routeForm.stops_summary} onChange={(e) => setRouteForm({ ...routeForm, stops_summary: e.target.value })} />
              <Button type="submit" className="col-span-2">Add Route</Button>
            </form>
          </Card>

          <Card className="p-5">
            <h3 className="text-sm font-bold mb-3">Assign Student Pickup</h3>
            <form onSubmit={(e) => { e.preventDefault(); assignMut.mutate(); }} className="space-y-3">
              <Select required value={assignForm.route_id} onChange={(e) => setAssignForm({ ...assignForm, route_id: e.target.value })}>
                <option value="">Select Route</option>
                {routes.map((r: any) => <option key={r.id} value={r.id}>{r.route_name} ({r.vehicle_number})</option>)}
              </Select>
              <Select required value={assignForm.student_id} onChange={(e) => setAssignForm({ ...assignForm, student_id: e.target.value })}>
                <option value="">Select Student</option>
                {students.map((s: any) => <option key={s.id} value={s.id}>{s.full_name}</option>)}
              </Select>
              <div className="grid grid-cols-2 gap-3">
                <Input required placeholder="Pickup Stop" value={assignForm.pickup_stop} onChange={(e) => setAssignForm({ ...assignForm, pickup_stop: e.target.value })} />
                <Input placeholder="07:30" value={assignForm.pickup_time} onChange={(e) => setAssignForm({ ...assignForm, pickup_time: e.target.value })} />
              </div>
              <Button type="submit" className="w-full">Assign Transport</Button>
            </form>
          </Card>
        </div>
      )}

      <div className="grid lg:grid-cols-2 gap-6">
        <Card>
          <CardHeader><div className="flex items-center gap-2"><Bus className="h-4 w-4 text-blue-600" /><h2 className="text-sm font-bold">Routes</h2></div></CardHeader>
          <CardContent className="divide-y divide-slate-100 p-0">
            {routes.map((r: any) => (
              <div key={r.id} className="p-4 text-xs flex justify-between">
                <div>
                  <p className="font-bold text-slate-900">{r.route_name} ({r.vehicle_number})</p>
                  <p className="text-slate-500">Driver: {r.driver_name} ({r.driver_phone})</p>
                  {r.stops_summary && <p className="text-slate-400 mt-0.5">{r.stops_summary}</p>}
                </div>
                <Badge tone="blue">{r.assigned_students}/{r.capacity}</Badge>
              </div>
            ))}
          </CardContent>
        </Card>

        <Card>
          <CardHeader><h2 className="text-sm font-bold">Student Assignments</h2></CardHeader>
          <CardContent className="divide-y divide-slate-100 p-0">
            {assignments.map((a: any) => (
              <div key={a.id} className="p-4 text-xs flex justify-between">
                <div><p className="font-bold text-slate-900">{a.student_name}</p><p className="text-slate-500">{a.route_name} • {a.pickup_stop}</p></div>
                <Badge tone="green">{a.pickup_time}</Badge>
              </div>
            ))}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}

export function ReceptionPage() {
  const qc = useQueryClient();
  const [visitorForm, setVisitorForm] = useState({ visitor_name: '', phone: '', purpose: '', person_to_meet: '', badge_number: '' });
  const [inqForm, setInqForm] = useState({ student_name: '', parent_name: '', email: '', phone: '', target_grade: '', notes: '' });

  const { data: visitors = [] } = useQuery({ queryKey: ['visitors'], queryFn: async () => (await api.get('/campus/reception/visitors')).data });
  const { data: inquiries = [] } = useQuery({ queryKey: ['inquiries'], queryFn: async () => (await api.get('/campus/reception/inquiries')).data });

  const addVisitorMut = useMutation({
    mutationFn: () => api.post('/campus/reception/visitors', visitorForm),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['visitors'] }); setVisitorForm({ visitor_name: '', phone: '', purpose: '', person_to_meet: '', badge_number: '' }); },
  });
  const checkOutMut = useMutation({
    mutationFn: (id: string) => api.post(`/campus/reception/visitors/${id}/checkout`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['visitors'] }),
  });
  const addInqMut = useMutation({
    mutationFn: () => api.post('/campus/reception/inquiries', inqForm),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['inquiries'] }); setInqForm({ student_name: '', parent_name: '', email: '', phone: '', target_grade: '', notes: '' }); },
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-extrabold text-slate-900">Front Desk & Admissions Reception</h1>
        <p className="text-xs text-slate-500">Visitor gate logs & prospective student admission inquiries</p>
      </div>
      <div className="grid lg:grid-cols-2 gap-6">
        <Card className="p-5 space-y-4">
          <h3 className="text-sm font-bold flex items-center gap-2"><UserCheck className="h-4 w-4 text-blue-600" /> Visitor Check-In</h3>
          <form onSubmit={(e) => { e.preventDefault(); addVisitorMut.mutate(); }} className="grid grid-cols-2 gap-3">
            <Input required placeholder="Visitor Name" value={visitorForm.visitor_name} onChange={(e) => setVisitorForm({ ...visitorForm, visitor_name: e.target.value })} />
            <Input required placeholder="Phone" value={visitorForm.phone} onChange={(e) => setVisitorForm({ ...visitorForm, phone: e.target.value })} />
            <Input required placeholder="Purpose" value={visitorForm.purpose} onChange={(e) => setVisitorForm({ ...visitorForm, purpose: e.target.value })} />
            <Input placeholder="Person to Meet" value={visitorForm.person_to_meet} onChange={(e) => setVisitorForm({ ...visitorForm, person_to_meet: e.target.value })} />
            <Button type="submit" className="col-span-2">Check In Visitor</Button>
          </form>
          <div className="divide-y divide-slate-100 text-xs">
            {visitors.map((v: any) => (
              <div key={v.id} className="py-2.5 flex items-center justify-between">
                <div><p className="font-bold text-slate-900">{v.visitor_name}</p><p className="text-slate-500">{v.purpose} • {v.person_to_meet || 'Front Desk'}</p></div>
                {v.check_out_at ? <Badge tone="green">Checked Out</Badge> : <Button size="sm" variant="outline" onClick={() => checkOutMut.mutate(v.id)}>Check Out</Button>}
              </div>
            ))}
          </div>
        </Card>

        <Card className="p-5 space-y-4">
          <h3 className="text-sm font-bold flex items-center gap-2"><Users className="h-4 w-4 text-emerald-600" /> Admission Inquiry</h3>
          <form onSubmit={(e) => { e.preventDefault(); addInqMut.mutate(); }} className="grid grid-cols-2 gap-3">
            <Input required placeholder="Student Name" value={inqForm.student_name} onChange={(e) => setInqForm({ ...inqForm, student_name: e.target.value })} />
            <Input required placeholder="Parent Name" value={inqForm.parent_name} onChange={(e) => setInqForm({ ...inqForm, parent_name: e.target.value })} />
            <Input required placeholder="Phone" value={inqForm.phone} onChange={(e) => setInqForm({ ...inqForm, phone: e.target.value })} />
            <Input required placeholder="Target Grade" value={inqForm.target_grade} onChange={(e) => setInqForm({ ...inqForm, target_grade: e.target.value })} />
            <Button type="submit" className="col-span-2">Log Inquiry</Button>
          </form>
          <div className="divide-y divide-slate-100 text-xs">
            {inquiries.map((q: any) => (
              <div key={q.id} className="py-2.5 flex items-center justify-between">
                <div><p className="font-bold text-slate-900">{q.student_name} ({q.target_grade})</p><p className="text-slate-500">Parent: {q.parent_name} • {q.phone}</p></div>
                <Badge tone="blue">{q.status}</Badge>
              </div>
            ))}
          </div>
        </Card>
      </div>
    </div>
  );
}

export function DigitalIDCardPage() {
  const { user, activeChildId } = useAuth();
  const { data: card } = useQuery({
    queryKey: ['digital-id', activeChildId],
    queryFn: async () => (await api.get('/academic/digital-id', { params: user?.role === 'parent' && activeChildId ? { student_id: activeChildId } : {} })).data,
  });

  if (!card) return <div className="p-6 text-sm text-slate-500">Loading digital ID card...</div>;

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between no-print">
        <div>
          <h1 className="text-2xl font-extrabold text-slate-900">Digital School ID Card</h1>
          <p className="text-xs text-slate-500">Official campus identity credential</p>
        </div>
        <Button variant="outline" onClick={() => window.print()}><Printer className="h-4 w-4" /> Print ID Card</Button>
      </div>

      <Card className="max-w-md mx-auto overflow-hidden shadow-xl border-2">
        <div className="p-5 text-white flex items-center justify-between" style={{ backgroundColor: card.primary_color || '#1D4ED8' }}>
          <div className="flex items-center gap-3">
            <img src={card.school_logo || '/logo-icon.png'} alt="Logo" className="h-10 w-10 rounded-xl bg-white p-1 object-contain" />
            <div>
              <h2 className="text-base font-extrabold">{card.school_name}</h2>
              <p className="text-[11px] opacity-85">Academic Year {card.academic_year}</p>
            </div>
          </div>
          <span className="text-[11px] font-mono bg-white/20 px-2 py-1 rounded-lg uppercase">{card.school_code}</span>
        </div>
        <div className="p-6 space-y-4 bg-white">
          <div className="flex items-center gap-4">
            <div className="h-16 w-16 rounded-2xl flex items-center justify-center text-xl font-extrabold text-white" style={{ backgroundColor: card.secondary_color || '#4B7A3F' }}>
              {card.full_name.slice(0, 2).toUpperCase()}
            </div>
            <div>
              <h3 className="text-lg font-extrabold text-slate-900">{card.full_name}</h3>
              <Badge tone="blue">{card.role.replace('_', ' ').toUpperCase()}</Badge>
              <p className="text-xs text-slate-500 mt-1">{card.email}</p>
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3 bg-slate-50 rounded-xl p-4 text-xs">
            <div><span className="text-slate-400">Card Code</span><p className="font-mono font-bold text-slate-900">{card.card_code}</p></div>
            {card.class_name && <div><span className="text-slate-400">Class</span><p className="font-bold text-slate-900">{card.class_name}</p></div>}
            {card.admission_number && <div><span className="text-slate-400">Admission #</span><p className="font-bold text-slate-900">{card.admission_number}</p></div>}
            <div><span className="text-slate-400">Contact</span><p className="font-bold text-slate-900">{card.guardian_phone || 'Verified'}</p></div>
          </div>
        </div>
      </Card>
    </div>
  );
}
