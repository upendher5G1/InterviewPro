import { Link } from "react-router-dom";
import { recruiterApi } from "../../api/endpoints";
import { Card, Empty, Loadable, PageHeader, StatusBadge } from "../../components/ui";
import { useLoad } from "../../hooks/useLoad";
import { fmtDate, fmtScore } from "../../utils/format";

export default function RecruiterDashboard() {
  const state = useLoad(() => recruiterApi.dashboard());
  return (
    <>
      <PageHeader title="Dashboard" />
      <Loadable state={state}>
        {(d) => !d.company ? (
          <Card title="Get started"><p className="text-sm">{d.next_steps?.[0]} <Link className="text-indigo-600" to="/recruiter/company">Create company profile</Link></p></Card>
        ) : (
          <div className="grid gap-4 lg:grid-cols-3">
            <Card title={d.company.name}>
              <dl className="grid grid-cols-2 gap-1 text-sm">
                {Object.entries(d.jobs).map(([k, v]) => <><dt key={k} className="text-slate-500">{k.toLowerCase()} jobs</dt><dd className="font-medium">{v}</dd></>)}
                <dt className="text-slate-500">Applications</dt><dd className="font-medium">{d.applications.total}</dd>
                <dt className="text-slate-500">Interviews done</dt><dd className="font-medium">{d.interviews.completed}</dd>
                <dt className="text-slate-500">In progress</dt><dd className="font-medium">{d.interviews.in_progress}</dd>
              </dl>
            </Card>
            <Card title="Recent applications" className="lg:col-span-2">
              {d.recent_applications.length === 0 ? <Empty>No applications yet.</Empty> : (
                <ul className="divide-y divide-slate-100 text-sm">{d.recent_applications.map((a) => (
                  <li key={a.id} className="flex items-center justify-between py-2"><span>{a.candidate} - {a.job}</span><span className="flex gap-2"><StatusBadge value={a.status} />{fmtDate(a.applied_at)}</span></li>))}</ul>
              )}
            </Card>
            <Card title="Recently completed AI interviews" className="lg:col-span-3">
              {d.recent_completed_interviews.length === 0 ? <Empty>None yet.</Empty> : (
                <ul className="divide-y divide-slate-100 text-sm">{d.recent_completed_interviews.map((i) => (
                  <li key={i.id} className="flex items-center justify-between py-2"><span>{i.candidate} - {i.role}</span>
                    <span className="flex gap-3">{fmtScore(i.overall_score)}<Link className="text-indigo-600" to={`/recruiter/interviews/${i.id}`}>Report</Link></span></li>))}</ul>
              )}
            </Card>
          </div>
        )}
      </Loadable>
    </>
  );
}
