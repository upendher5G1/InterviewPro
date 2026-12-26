import { Link, useParams } from "react-router-dom";
import { recruiterApi, downloadFile } from "../../api/endpoints";
import { Empty, Loadable, PageHeader, StatusBadge, Card } from "../../components/ui";
import { useLoad } from "../../hooks/useLoad";
import { fmtDate, fmtScore } from "../../utils/format";
import ReportView from "../shared/ReportView";

export function RecruiterInterviewsPage() {
  const state = useLoad(() => recruiterApi.interviews());
  return (
    <>
      <PageHeader title="AI interview reports" subtitle="Interviews taken by candidates who applied to your jobs." />
      <Loadable state={state}>
        {(data) => {
          const rows = data.results ?? data;
          return rows.length === 0 ? <Empty>No interviews yet.</Empty> : (
            <Card><ul className="divide-y divide-slate-100">
              {rows.map((i) => (
                <li key={i.id} className="flex flex-wrap items-center justify-between gap-2 py-3 text-sm">
                  <div><p className="font-medium text-slate-900">{i.candidate} - {i.role}</p>
                    <p className="text-slate-500">{fmtDate(i.started_at)} - rounds: {i.rounds.map((r) => `${r.round_number}:${r.state[0]}${r.best_score !== null ? ` ${Math.round(r.best_score)}` : ""}`).join("  ")}</p></div>
                  <div className="flex items-center gap-3"><StatusBadge value={i.status} />{fmtScore(i.overall_score)}<Link className="text-indigo-600" to={`/recruiter/interviews/${i.id}`}>Open</Link></div>
                </li>
              ))}
            </ul></Card>
          );
        }}
      </Loadable>
    </>
  );
}

export function RecruiterReportPage() {
  const { id } = useParams();
  const state = useLoad(() => recruiterApi.report(id), [id]);
  return (
    <>
      <PageHeader title="Interview report" />
      <Loadable state={state}>
        {(r) => <ReportView report={r} recruiter onChanged={state.reload} onPdf={() => downloadFile(`/recruiter/interviews/${id}/report.pdf`, "interview-report.pdf")} />}
      </Loadable>
    </>
  );
}
