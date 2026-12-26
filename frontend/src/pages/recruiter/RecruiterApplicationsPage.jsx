import { useState } from "react";
import { Link } from "react-router-dom";
import { applicationApi, unwrap } from "../../api/endpoints";
import { Alert, Empty, Loadable, PageHeader, SelectField, StatusBadge, Card } from "../../components/ui";
import { useLoad } from "../../hooks/useLoad";
import { parseError } from "../../utils/errors";
import { fmtDate } from "../../utils/format";

export default function RecruiterApplicationsPage() {
  const [status, setStatus] = useState("");
  const state = useLoad(() => applicationApi.list(status ? { status } : {}), [status]);
  const [err, setErr] = useState("");
  const act = (fn, id) => async () => { setErr(""); try { await fn(id); state.reload(); } catch (e) { setErr(parseError(e).message); } };
  return (
    <>
      <PageHeader title="Applications" />
      <div className="mb-3 max-w-xs"><SelectField label="Status" value={status} onChange={(e) => setStatus(e.target.value)}
        options={[{ value: "", label: "All" }, ...["APPLIED", "SHORTLISTED", "REJECTED", "WITHDRAWN"].map((v) => ({ value: v, label: v.toLowerCase() }))]} /></div>
      <Alert>{err}</Alert>
      <Loadable state={state}>
        {(data) => {
          const rows = unwrap(data);
          return rows.length === 0 ? <Empty>No applications.</Empty> : (
            <Card>
              <ul className="divide-y divide-slate-100">
                {rows.map((a) => (
                  <li key={a.id} className="py-3 text-sm">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div>
                        <Link className="font-medium text-indigo-700" to={`/recruiter/candidates/${a.candidate.id}`}>{a.candidate.name}</Link>
                        <span className="text-slate-500"> - {a.job_detail.title} - {fmtDate(a.created_at)}</span>
                        <p className="text-xs text-slate-500">{a.candidate.headline} {a.candidate.skills?.slice(0, 6).join(", ")}</p>
                      </div>
                      <div className="flex items-center gap-3">
                        <StatusBadge value={a.status} />
                        {a.status === "APPLIED" && <button className="text-emerald-700" onClick={act(applicationApi.shortlist, a.id)}>Shortlist</button>}
                        {["APPLIED", "SHORTLISTED"].includes(a.status) && <button className="text-red-600" onClick={act(applicationApi.reject, a.id)}>Reject</button>}
                      </div>
                    </div>
                    {a.cover_note && <p className="mt-1 text-slate-600">"{a.cover_note}"</p>}
                  </li>
                ))}
              </ul>
            </Card>
          );
        }}
      </Loadable>
    </>
  );
}
