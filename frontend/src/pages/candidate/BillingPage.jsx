import { useState } from "react";
import { billingApi } from "../../api/endpoints";
import { Alert, Badge, Button, Card, Empty, Loadable, PageHeader, StatusBadge } from "../../components/ui";
import { useLoad } from "../../hooks/useLoad";
import { parseError } from "../../utils/errors";
import { fmtDate, fmtMoney } from "../../utils/format";

function loadRazorpay() {
  return new Promise((resolve, reject) => {
    if (window.Razorpay) return resolve();
    const s = document.createElement("script");
    s.src = "https://checkout.razorpay.com/v1/checkout.js";
    s.onload = resolve;
    s.onerror = () => reject(new Error("Could not load Razorpay checkout."));
    document.body.appendChild(s);
  });
}

export default function BillingPage() {
  const plans = useLoad(() => billingApi.plans());
  const sub = useLoad(() => billingApi.subscription());
  const pays = useLoad(() => billingApi.payments());
  const [msg, setMsg] = useState({ ok: "", err: "" });
  const [busy, setBusy] = useState("");
  const refresh = () => { sub.reload(); pays.reload(); };

  async function buy(plan) {
    setMsg({ ok: "", err: "" });
    setBusy(plan.code);
    try {
      const { payment, checkout } = await billingApi.checkout(plan.code);
      const c = checkout;
      if (c.mock) {
        // Development provider: the server issued a signed fake payment. No money moves.
        await billingApi.verify(payment.id, c.payment_id, c.signature);
        setMsg({ ok: `MOCK payment completed for ${plan.name}. No money was charged.`, err: "" });
        refresh();
      } else {
        await loadRazorpay();
        await new Promise((resolve, reject) => {
          const rz = new window.Razorpay({
            key: c.key_id, amount: c.amount, currency: c.currency, order_id: c.order_id, name: "InterviewPro AI", description: plan.name,
            handler: async (res) => {
              try {
                await billingApi.verify(payment.id, res.razorpay_payment_id, res.razorpay_signature);
                setMsg({ ok: "Payment confirmed.", err: "" });
                refresh();
                resolve();
              } catch (e) { reject(e); }
            },
            modal: { ondismiss: () => resolve() },
          });
          rz.on("payment.failed", () => reject(new Error("Payment failed.")));
          rz.open();
        });
      }
    } catch (err) {
      setMsg({ ok: "", err: err.response ? parseError(err).message : err.message });
    } finally {
      setBusy("");
    }
  }
  async function cancel() {
    if (!window.confirm("Cancel at the end of the current period?")) return;
    try { await billingApi.cancel(); refresh(); } catch (e) { setMsg({ ok: "", err: parseError(e).message }); }
  }

  return (
    <>
      <PageHeader title="Plan and billing" />
      <Alert>{msg.err}</Alert>
      <Alert kind="success">{msg.ok}</Alert>
      <Loadable state={sub}>
        {(s) => (
          <Card title="Your plan" className="mb-4">
            <p className="text-sm">Plan: <b>{s.entitlements.plan}</b>. Interviews used this period: {s.entitlements.interviews_used}
              {s.entitlements.interviews_limit !== null ? ` of ${s.entitlements.interviews_limit}` : " (unlimited)"}.</p>
            {s.subscription && (
              <p className="mt-1 text-sm text-slate-600">Active until {fmtDate(s.subscription.period_end)}. {s.subscription.cancel_at_period_end
                ? "Cancels at period end." : <button className="text-red-600" onClick={cancel}>Cancel subscription</button>}</p>
            )}
          </Card>
        )}
      </Loadable>
      <Loadable state={plans}>
        {(list) => (
          <div className="grid gap-4 sm:grid-cols-2">
            {list.map((p) => (
              <Card key={p.id} title={p.name}>
                <p className="text-2xl font-semibold">{fmtMoney(p.price_minor, p.currency)} <span className="text-sm font-normal text-slate-500">/ {p.period_days} days</span></p>
                <p className="mt-1 text-sm text-slate-600">{p.description}</p>
                <p className="mt-1 text-sm text-slate-600">{p.interviews_per_period === null ? "Unlimited interviews" : `${p.interviews_per_period} interviews`}</p>
                <div className="mt-3"><Button loading={busy === p.code} onClick={() => buy(p)}>Choose plan</Button></div>
              </Card>
            ))}
          </div>
        )}
      </Loadable>
      <p className="mt-3 text-xs text-slate-500">If this deployment uses the development payment provider, checkout is a <Badge tone="amber">MOCK</Badge> and no money is charged. Live Razorpay checkout needs your own keys and has not been tested end to end.</p>
      <Loadable state={pays}>
        {(list) => (
          <Card title="Payment history" className="mt-4">
            {list.length === 0 ? <Empty>No payments yet.</Empty> : (
              <ul className="divide-y divide-slate-100 text-sm">
                {list.map((p) => <li key={p.id} className="flex items-center justify-between py-2"><span>{p.plan} - {fmtMoney(p.amount_minor, p.currency)} ({p.provider})</span><span className="flex items-center gap-2"><StatusBadge value={p.status} />{fmtDate(p.created_at)}</span></li>)}
              </ul>
            )}
          </Card>
        )}
      </Loadable>
    </>
  );
}
