import { useState } from "react";
import { applicationApi, jobApi } from "../../api/endpoints";
import { Alert, Badge, Button, Card, Empty, Loadable, PageHeader, StatusBadge, TextArea, TextField } from "../../components/ui";
import { useLoad } from "../../hooks/useLoad";
import { parseError } from "../../utils/errors";
import { fmtDate, titleCase } from "../../utils/format";
import { unwrap } from "../../api/endpoints";

export function JobsPage() {
  const [q, setQ] = useState("");
  const [query, setQuery] = useState("");
  const state = useLoad(() => jobApi.list({ q: query }), [query]);
  const [applying, setApplying] = useState(null);
  const [note, setNote] = useState("");
  const [msg, setMsg] = useState({ ok: "", err: "" });

  async function apply(job) {
    setMsg({ ok: "", err: "" });
    try {
      await applicationApi.apply(job.id, note);
      setApplying(null);
      setNote("");
      setMsg({ ok: `Applied to ${job.title}.`, err: "" });
      state.reload();
    } catch (err) {
      setMsg({ ok: "", err: parseError(err).message || "Could not apply." });
    }
  }
  return (
    <>
      <PageHeader title="Jobs" subtitle="Open positions. Applying shares your primary resume with the recruiter." />
      <form onSubmit={(e) => { e.preventDefault(); setQuery(q); }} className="mb-4 flex gap-2">
        <div className="flex-1"><TextField label="Search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Title or keyword" /></div>
        <div className="self-end"><Button type="submit">Search</Button></div>
      </form>
      <Alert>{msg.err}</Alert>
      <Alert kind="success">{msg.ok}</Alert>
      <Loadable state={state}>
        {(data) => {
          const jobs = unwrap(data);
          return jobs.length === 0 ? <Empty>No open jobs match.</Empty> : (
            <div className="space-y-3">
              {jobs.map((j) => (
                <Card key={j.id}>
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <h3 className="font-semibold text-slate-900">{j.title}</h3>
                      <p className="text-sm text-slate-500">{j.company?.name} - {j.location || "Location flexible"} - {titleCase(j.employment_type)}</p>
                    </div>
                    {j.has_applied ? <Badge tone="green">Applied</Badge> : <Button variant="secondary" onClick={() => setApplying(applying === j.id ? null : j.id)}>Apply</Button>}
                  </div>
                  <p className="mt-2 line-clamp-3 whitespace-pre-line text-sm text-slate-700">{j.description}</p>
                  {applying === j.id && (
                    <div className="mt-3 space-y-2">
                      <TextArea label="Cover note (optional)" value={note} onChange={(e) => setNote(e.target.value)} rows={3} />
                      <Button onClick={() => apply(j)}>Submit application</Button>
                    </div>
                  )}
                </Card>
              ))}
            </div>
          );
        }}
      </Loadable>
    </>
  );
}

export function MyApplicationsPage() {
  const state = useLoad(() => applicationApi.list());
  const [err, setErr] = useState("");
  async function withdraw(id) {
    if (!window.confirm("Withdraw this application?")) return;
    try { await applicationApi.withdraw(id); state.reload(); } catch (e) { setErr(parseError(e).message); }
  }
  return (
    <>
      <PageHeader title="My applications" />
      <Alert>{err}</Alert>
      <Loadable state={state}>
        {(data) => {
          const rows = unwrap(data);
          return rows.length === 0 ? <Empty>You have not applied to any job yet.</Empty> : (
            <Card>
              <ul className="divide-y divide-slate-100">
                {rows.map((a) => (
                  <li key={a.id} className="flex flex-wrap items-center justify-between gap-2 py-3 text-sm">
                    <div>
                      <p className="font-medium text-slate-900">{a.job_detail.title}</p>
                      <p className="text-slate-500">{a.job_detail.company} - applied {fmtDate(a.created_at)}</p>
                    </div>
                    <div className="flex items-center gap-3">
                      <StatusBadge value={a.status} />
                      {["APPLIED", "SHORTLISTED"].includes(a.status) && <button className="text-red-600" onClick={() => withdraw(a.id)}>Withdraw</button>}
                    </div>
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
