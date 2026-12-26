import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { interviewApi, jobApi } from "../../api/endpoints";
import CapabilityBanner from "../../components/CapabilityBanner";
import { Alert, Button, Card, Empty, Loadable, PageHeader, SelectField, StatusBadge } from "../../components/ui";
import { useLoad } from "../../hooks/useLoad";
import { parseError } from "../../utils/errors";
import { fmtDate } from "../../utils/format";

export default function InterviewsPage() {
  const navigate = useNavigate();
  const attempts = useLoad(() => interviewApi.list());
  const roles = useLoad(() => jobApi.roles());
  const caps = useLoad(() => interviewApi.capabilities());
  const [role, setRole] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function start() {
    setError("");
    setBusy(true);
    try {
      const a = await interviewApi.start(role);
      navigate(`/candidate/interviews/${a.id}`);
    } catch (err) {
      const p = parseError(err);
      if (p.code === "resume_required") setError("Upload a resume first. Go to Resumes.");
      else setError(p.message || Object.values(p.fields).join(" "));
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <PageHeader title="AI interviews" subtitle="Five rounds: resume, technical, coding or practical, HR and managerial. Pass each at 70% or retry with fresh questions." />
      <CapabilityBanner caps={caps.data} />
      <Card title="Start an interview" className="mb-4">
        <Alert>{error}</Alert>
        <Loadable state={roles}>
          {(list) => (
            <div className="flex flex-wrap items-end gap-3">
              <div className="min-w-64 flex-1">
                <SelectField label="Job role" value={role} onChange={(e) => setRole(e.target.value)}
                  options={[{ value: "", label: "Select a role..." },
                    ...list.map((r) => ({ value: r.id, label: `${r.name}${r.category ? ` (${r.category.name ?? r.category})` : ""}` }))]} />
              </div>
              <Button onClick={start} disabled={!role} loading={busy}>Start / resume</Button>
            </div>
          )}
        </Loadable>
        <p className="mt-2 text-xs text-slate-500">If you already have an interview in progress for a role, this reopens it. A resume is required.</p>
      </Card>
      <Loadable state={attempts}>
        {(list) => list.length === 0 ? <Empty>No interviews yet.</Empty> : (
          <Card title="History">
            <ul className="divide-y divide-slate-100">
              {list.map((a) => (
                <li key={a.id} className="flex flex-wrap items-center justify-between gap-2 py-3 text-sm">
                  <div>
                    <p className="font-medium text-slate-900">{a.role.name}</p>
                    <p className="text-slate-500">Started {fmtDate(a.started_at)} - {a.rounds.filter((r) => r.state === "PASSED").length}/{a.rounds.length} rounds passed</p>
                  </div>
                  <div className="flex items-center gap-3">
                    <StatusBadge value={a.status} />
                    <Link className="text-indigo-600" to={`/candidate/interviews/${a.id}`}>Open</Link>
                    <Link className="text-indigo-600" to={`/candidate/interviews/${a.id}/report`}>Report</Link>
                  </div>
                </li>
              ))}
            </ul>
          </Card>
        )}
      </Loadable>
    </>
  );
}
