import { Link } from "react-router-dom";
import { candidateApi } from "../../api/endpoints";
import { Card, Empty, Loadable, PageHeader, ProgressBar, StatusBadge } from "../../components/ui";
import { useLoad } from "../../hooks/useLoad";
import { fmtDate, fmtScore } from "../../utils/format";

export default function CandidateDashboard() {
  const state = useLoad(() => candidateApi.dashboard());
  return (
    <>
      <PageHeader title="Dashboard" subtitle="Your preparation at a glance." />
      <Loadable state={state}>
        {(d) => (
          <div className="grid gap-4 lg:grid-cols-3">
            <Card title="Next steps" className="lg:col-span-2">
              {d.next_steps.length === 0 ? <Empty>You are all caught up.</Empty> : (
                <ul className="list-disc space-y-1 pl-5 text-sm text-slate-700">{d.next_steps.map((s) => <li key={s}>{s}</li>)}</ul>
              )}
            </Card>
            <Card title="Profile completeness" action={<Link to="/candidate/profile" className="text-sm text-indigo-600">Edit</Link>}>
              <p className="mb-2 text-2xl font-semibold">{d.profile.percent}%</p>
              <ProgressBar value={d.profile.percent} />
              {d.profile.missing.length > 0 && <p className="mt-2 text-xs text-slate-500">Missing: {d.profile.missing.join(", ")}</p>}
              <p className="mt-3 text-sm">
                Resume: {d.resume.ready_for_interviews ? <span className="font-medium text-emerald-700">ready</span> :
                  <Link to="/candidate/resumes" className="font-medium text-red-600">upload required</Link>}
              </p>
            </Card>
            <Card title="Active interviews" className="lg:col-span-2" action={<Link to="/candidate/interviews" className="text-sm text-indigo-600">All</Link>}>
              {d.interviews.active.length === 0 ? <Empty>No interview in progress. <Link className="text-indigo-600" to="/candidate/interviews">Start one</Link>.</Empty> : (
                <ul className="divide-y divide-slate-100">
                  {d.interviews.active.map((a) => (
                    <li key={a.id} className="flex items-center justify-between py-2 text-sm">
                      <span>{a.role.name}</span>
                      <Link className="text-indigo-600" to={`/candidate/interviews/${a.id}`}>Open</Link>
                    </li>
                  ))}
                </ul>
              )}
            </Card>
            <Card title="Totals">
              <dl className="grid grid-cols-2 gap-2 text-sm">
                <dt className="text-slate-500">Attempts</dt><dd className="font-medium">{d.interviews.total_attempts}</dd>
                <dt className="text-slate-500">Completed</dt><dd className="font-medium">{d.interviews.completed}</dd>
                <dt className="text-slate-500">Rounds passed</dt><dd className="font-medium">{d.interviews.rounds_passed}</dd>
                <dt className="text-slate-500">Applications</dt><dd className="font-medium">{d.applications.total}</dd>
              </dl>
            </Card>
            <Card title="Recent results" className="lg:col-span-2">
              {d.recent_results.length === 0 ? <Empty>No results yet.</Empty> : (
                <ul className="divide-y divide-slate-100 text-sm">
                  {d.recent_results.map((r, i) => (
                    <li key={i} className="flex items-center justify-between py-2">
                      <span>{r.role} - round {r.round_number}: {r.title}</span>
                      <span className="flex items-center gap-2">{fmtScore(r.score)} <StatusBadge value={r.passed ? "PASSED" : "FAILED"} /> <span className="text-xs text-slate-400">{fmtDate(r.date)}</span></span>
                    </li>
                  ))}
                </ul>
              )}
            </Card>
            <Card title="Topics to revise">
              {d.weak_topics.length === 0 ? <Empty>Nothing flagged yet.</Empty> : (
                <ul className="flex flex-wrap gap-2">{d.weak_topics.map((t) => <li key={t} className="rounded-full bg-amber-50 px-2 py-1 text-xs text-amber-800">{t}</li>)}</ul>
              )}
            </Card>
          </div>
        )}
      </Loadable>
    </>
  );
}
