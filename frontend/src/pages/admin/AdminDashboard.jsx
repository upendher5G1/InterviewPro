import { adminApi } from "../../api/endpoints";
import { Card, Empty, Loadable, PageHeader } from "../../components/ui";
import { useLoad } from "../../hooks/useLoad";
import { fmtMoney } from "../../utils/format";

const Kv = ({ data }) => (
  Object.keys(data ?? {}).length === 0 ? <Empty>No data yet.</Empty> : (
    <dl className="grid grid-cols-2 gap-1 text-sm">{Object.entries(data).map(([k, v]) => (<><dt key={`${k}d`} className="text-slate-500">{k.replace(/_/g, " ").toLowerCase()}</dt><dd key={k} className="font-medium">{v}</dd></>))}</dl>
  )
);

export default function AdminDashboard() {
  const state = useLoad(() => adminApi.stats());
  return (
    <>
      <PageHeader title="Platform overview" />
      <Loadable state={state}>
        {(s) => (
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
            <Card title="Users"><Kv data={s.users.by_role} /><p className="mt-2 text-xs text-slate-500">{s.users.new_last_30_days} new in 30 days - {s.users.inactive} inactive</p></Card>
            <Card title="AI interviews"><Kv data={s.interviews.by_status} /></Card>
            <Card title="Applications"><Kv data={s.applications} /></Card>
            <Card title="Live interviews"><Kv data={s.live_sessions} /></Card>
            <Card title="Revenue (paid)">{Object.keys(s.revenue).length === 0 ? <Empty>No payments yet.</Empty> : Object.entries(s.revenue).map(([c, v]) => <p key={c} className="text-2xl font-semibold">{fmtMoney(v, c)}</p>)}</Card>
            <Card title="Question bank (active)"><Kv data={s.question_bank} /></Card>
            <Card title="Round pass rates" className="md:col-span-2 xl:col-span-3">
              {s.interviews.rounds.length === 0 ? <Empty>No finished rounds yet.</Empty> : (
                <table className="w-full text-sm"><thead><tr className="text-left text-slate-500"><th>Round</th><th>Finished</th><th>Passed</th><th>Pass rate</th><th>Avg score</th></tr></thead>
                  <tbody>{s.interviews.rounds.map((r) => <tr key={r.round_number} className="border-t border-slate-100"><td>{r.round_number}</td><td>{r.finished}</td><td>{r.passed}</td><td>{r.pass_rate ?? "-"}%</td><td>{r.average_score ?? "-"}</td></tr>)}</tbody></table>
              )}
            </Card>
          </div>
        )}
      </Loadable>
    </>
  );
}
