import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { CreditCard, Plus, Receipt } from 'lucide-react';
import { api } from '@/api/client';
import { useAuth } from '@/contexts/AuthContext';
import { Badge, Button, Card, CardContent, CardHeader, Input, Modal, Select } from '@/components/ui/primitives';
import { formatCurrency, formatDate } from '@/lib/utils';

export function FeesPaymentsPage() {
  const { user, activeChildId } = useAuth();
  const qc = useQueryClient();
  const canCreate = ['school_admin', 'principal', 'vice_principal', 'accountant'].includes(user?.role || '');

  const [createOpen, setCreateOpen] = useState(false);
  const [payFee, setPayFee] = useState<any>(null);
  const [gateway, setGateway] = useState<'stripe' | 'razorpay' | 'manual'>('stripe');
  const [payAmt, setPayAmt] = useState('');
  const [receiptToast, setReceiptToast] = useState('');
  const [form, setForm] = useState({ class_id: '', student_id: '', title: '', category: 'tuition', amount: '', due_date: '' });

  const { data: fees = [] } = useQuery({
    queryKey: ['fees', activeChildId],
    queryFn: async () => (await api.get('/fees', { params: activeChildId ? { student_id: activeChildId } : {} })).data,
  });

  const { data: payments = [] } = useQuery({
    queryKey: ['payments'],
    queryFn: async () => (await api.get('/fees/payments')).data,
  });

  const { data: classes = [] } = useQuery({
    queryKey: ['classes'],
    queryFn: async () => (await api.get('/academic/classes')).data,
    enabled: canCreate,
  });

  const { data: students = [] } = useQuery({
    queryKey: ['students'],
    queryFn: async () => (await api.get('/academic/students')).data,
    enabled: canCreate,
  });

  const createMut = useMutation({
    mutationFn: () =>
      api.post('/fees', {
        ...form,
        class_id: form.class_id || null,
        student_id: form.student_id || null,
        amount: Number(form.amount),
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['fees'] });
      setCreateOpen(false);
      setForm({ class_id: '', student_id: '', title: '', category: 'tuition', amount: '', due_date: '' });
    },
  });

  const payMut = useMutation({
    mutationFn: async () => {
      const init = await api.post(`/fees/${payFee.id}/initiate-checkout`, { gateway });
      if (init.data.checkout_url) {
        window.open(init.data.checkout_url, '_blank');
      }
      const res = await api.post(`/fees/${payFee.id}/pay`, {
        amount: Number(payAmt),
        gateway,
        gateway_order_id: init.data.order_id || init.data.session_id || '',
        payment_method: gateway === 'manual' ? 'cash' : 'card',
      });
      return res.data;
    },
    onSuccess: (res) => {
      setReceiptToast(`Payment successful! Receipt: ${res.receipt_number}`);
      setPayFee(null);
      qc.invalidateQueries({ queryKey: ['fees'] });
      qc.invalidateQueries({ queryKey: ['payments'] });
      qc.invalidateQueries({ queryKey: ['school-dashboard'] });
    },
  });

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-extrabold text-slate-900">Fees & Payments</h1>
          <p className="text-xs text-slate-500">Tuition invoices, online payment checkout & verified receipts</p>
        </div>
        {canCreate && (
          <Button onClick={() => setCreateOpen(true)}><Plus className="h-4 w-4" /> Create Fee Invoice</Button>
        )}
      </div>

      {receiptToast && (
        <div className="rounded-xl bg-emerald-50 border border-emerald-200 px-4 py-3 text-xs font-semibold text-emerald-800">
          {receiptToast}
        </div>
      )}

      <Card>
        <CardHeader><h2 className="text-sm font-bold text-slate-900">Fee Ledger</h2></CardHeader>
        <CardContent className="p-0 overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 text-slate-500 border-b border-slate-100">
              <tr>
                <th className="px-4 py-3">Student</th>
                <th className="px-4 py-3">Fee Item</th>
                <th className="px-4 py-3">Due Date</th>
                <th className="px-4 py-3">Amount</th>
                <th className="px-4 py-3">Balance</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {fees.length === 0 ? (
                <tr><td colSpan={7} className="px-4 py-8 text-center text-slate-500">No fee invoices found.</td></tr>
              ) : (
                fees.map((f: any) => (
                  <tr key={f.id}>
                    <td className="px-4 py-3 font-bold text-slate-900">{f.student_name} <span className="text-slate-400 font-normal">({f.class_name})</span></td>
                    <td className="px-4 py-3">{f.title} <Badge tone="slate">{f.category}</Badge></td>
                    <td className="px-4 py-3">{f.due_date}</td>
                    <td className="px-4 py-3">{formatCurrency(f.amount)}</td>
                    <td className="px-4 py-3 font-bold">{formatCurrency(f.balance)}</td>
                    <td className="px-4 py-3">
                      <Badge tone={f.status === 'paid' ? 'green' : f.status === 'overdue' ? 'red' : 'amber'}>{f.status}</Badge>
                    </td>
                    <td className="px-4 py-3 text-right">
                      {f.balance > 0 && (
                        <Button
                          size="sm"
                          onClick={() => {
                            setPayFee(f);
                            setPayAmt(String(f.balance));
                            setGateway(canCreate ? 'manual' : 'stripe');
                          }}
                        >
                          <CreditCard className="h-3.5 w-3.5" /> Pay
                        </Button>
                      )}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <div className="flex items-center gap-2"><Receipt className="h-4 w-4 text-emerald-600" /><h2 className="text-sm font-bold text-slate-900">Payment Receipts</h2></div>
        </CardHeader>
        <CardContent className="p-0 overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 text-slate-500 border-b border-slate-100">
              <tr>
                <th className="px-4 py-3">Receipt #</th>
                <th className="px-4 py-3">Student / Scope</th>
                <th className="px-4 py-3">Gateway</th>
                <th className="px-4 py-3">Amount</th>
                <th className="px-4 py-3">Paid At</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {payments.length === 0 ? (
                <tr><td colSpan={5} className="px-4 py-6 text-center text-slate-500">No payments recorded yet.</td></tr>
              ) : (
                payments.map((p: any) => (
                  <tr key={p.id}>
                    <td className="px-4 py-3 font-mono font-bold text-slate-800">{p.receipt_number}</td>
                    <td className="px-4 py-3">{p.student_name || p.payment_scope}</td>
                    <td className="px-4 py-3 uppercase">{p.gateway}</td>
                    <td className="px-4 py-3 font-bold text-emerald-700">{formatCurrency(p.amount, p.currency)}</td>
                    <td className="px-4 py-3">{formatDate(p.paid_at)}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </CardContent>
      </Card>

      <Modal open={createOpen} onClose={() => setCreateOpen(false)} title="Create Fee Invoice">
        <form onSubmit={(e) => { e.preventDefault(); createMut.mutate(); }} className="space-y-3">
          <Select value={form.class_id} onChange={(e) => setForm({ ...form, class_id: e.target.value, student_id: '' })}>
            <option value="">Bill Entire Class (optional)</option>
            {classes.map((c: any) => <option key={c.id} value={c.id}>{c.name} {c.section}</option>)}
          </Select>
          <Select value={form.student_id} onChange={(e) => setForm({ ...form, student_id: e.target.value, class_id: '' })}>
            <option value="">Or Select Single Student</option>
            {students.map((s: any) => <option key={s.id} value={s.id}>{s.full_name} ({s.admission_number})</option>)}
          </Select>
          <Input required placeholder="Invoice Title (e.g. Term 1 Tuition)" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} />
          <div className="grid grid-cols-2 gap-3">
            <Select value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })}>
              <option value="tuition">Tuition</option>
              <option value="transport">Transport</option>
              <option value="library">Library</option>
              <option value="exam">Exam</option>
            </Select>
            <Input type="number" step="0.01" required placeholder="Amount (USD)" value={form.amount} onChange={(e) => setForm({ ...form, amount: e.target.value })} />
          </div>
          <Input type="date" required value={form.due_date} onChange={(e) => setForm({ ...form, due_date: e.target.value })} />
          <Button type="submit" className="w-full" disabled={createMut.isPending}>Generate Invoices</Button>
        </form>
      </Modal>

      <Modal open={Boolean(payFee)} onClose={() => setPayFee(null)} title={`Pay: ${payFee?.title || ''}`}>
        <form onSubmit={(e) => { e.preventDefault(); payMut.mutate(); }} className="space-y-3">
          <Input type="number" step="0.01" required value={payAmt} onChange={(e) => setPayAmt(e.target.value)} />
          <Select value={gateway} onChange={(e) => setGateway(e.target.value as any)}>
            <option value="stripe">Stripe Checkout</option>
            <option value="razorpay">Razorpay</option>
            {canCreate && <option value="manual">Offline / Cash / Cheque (Accountant)</option>}
          </Select>
          <Button type="submit" className="w-full" disabled={payMut.isPending}>
            {payMut.isPending ? 'Processing...' : `Confirm Payment (${formatCurrency(Number(payAmt || 0))})`}
          </Button>
        </form>
      </Modal>
    </div>
  );
}
