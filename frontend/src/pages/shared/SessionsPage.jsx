import { useState } from "react";
import { Link } from "react-router-dom";
import { recruiterApi, sessionApi, unwrap } from "../../api/endpoints";
import { Alert, Button, Card, Empty, Loadable, PageHeader, SelectField, StatusBadge, TextArea, TextField } from "../../components/ui";
import { useAuth } from "../../context/AuthContext";
import { useLoad } from "../../hooks/useLoad";
import { parseError } from "../../utils/errors";
import { fmtDateTime } from "../../utils/format";

function ScheduleForm({ onCreated }) {
  const cands = useLoad(() => recruiterApi.candidates({ page_size: 100 }).then(unwrap));
  const [form, setForm] = useState({ candidate: "", title: "", scheduled_start: "", duration_minutes: 45, description: "" });
  const [errors, setErrors] = useState({});
  const [error, setError] = useState("");
  const set = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.value }));
  async function submit(e) {
    e.preventDefault();
    setError("");
    try {
      await sessionApi.create({ ...form, duration_minutes: Number(form.duration_minutes), scheduled_start: new Date(form.scheduled_start).toISOString() });
      setForm({ candidate: "", title: "", scheduled_start: "", duration_minutes: 45, description: "" });
      setErrors({});
      onCreated();
    } catch (err) {
      const p = parseError(err);
      setErrors(p.fields);
      setError(p.message);
    }
  }
  return (
    <Card title="Schedule a live interview" className="mb-4">
      <form onSubmit={submit} className="space-y-3" noValidate>
        <Alert>{error}</Alert>
        <div className="grid gap-3 sm:grid-cols-2">
          <SelectField label="Candidate" value={form.candidate} onChange={set("candidate")} error={errors.candidate}
            options={[{ value: "", label: "Select a candidate..." }, ...(cands.data ?? []).map((c) => ({ value: c.id, label: `${c.name} (${c.email})` }))]} />
          <TextField label="Title" value={form.title} onChange={set("title")} error={errors.title} />
          <TextField label="Start" type="datetime-local" value={form.scheduled_start} onChange={set("scheduled_start")} error={errors.scheduled_start} />
          <TextField label="Duration (minutes)" type="number" min="1" max="600" value={form.duration_minutes} onChange={set("duration_minutes")} error={errors.duration_minutes} />
        </div>
        <TextArea label="Notes for the candidate (optional)" rows={2} value={form.description} onChange={set("description")} />
        <Button type="submit">Send invitation</Button>
      </form>
    </Card>
  );
}

export default function SessionsPage() {
  const { user } = useAuth();
  const recruiter = user.role === "RECRUITER";
  const state = useLoad(() => sessionApi.list());
  const [err, setErr] = useState("");
  const run = (fn) => async () => { setErr(""); try { await fn(); state.reload(); } catch (e) { setErr(parseError(e).message); } };
  const base = recruiter ? "/recruiter/sessions" : "/candidate/sessions";
  return (
    <>
      <PageHeader title="Live interviews" subtitle="Human-to-human video interviews. Recording only happens if both of you consent inside the room."
        action={<Button variant="secondary" onClick={() => sessionApi.calendar()}>Download calendar (.ics)</Button>} />
      {recruiter && <ScheduleForm onCreated={state.reload} />}
      <Alert>{err}</Alert>
      <Loadable state={state}>
        {(rows) => rows.length === 0 ? <Empty>No live interviews yet.</Empty> : (
          <Card>
            <ul className="divide-y divide-slate-100">
              {rows.map((s) => (
                <li key={s.id} className="flex flex-wrap items-center justify-between gap-2 py-3 text-sm">
                  <div>
                    <p className="font-medium text-slate-900">{s.title}</p>
                    <p className="text-slate-500">{fmtDateTime(s.scheduled_start)} - {s.duration_minutes} min - with {s.other_party}</p>
                  </div>
                  <div className="flex flex-wrap items-center gap-3">
                    <StatusBadge value={s.status} />
                    {!recruiter && s.your_invitation === "PENDING" && s.status === "SCHEDULED" && (
                      <>
                        <button className="text-emerald-700" onClick={run(() => sessionApi.respond(s.id, true))}>Accept</button>
                        <button className="text-red-600" onClick={run(() => sessionApi.respond(s.id, false))}>Decline</button>
                      </>
                    )}
                    {s.can_join_now && <Link to={`${base}/${s.id}/room`}><Button>Join</Button></Link>}
                    {recruiter && ["SCHEDULED"].includes(s.status) && (
                      <>
                        <button className="text-indigo-600" onClick={() => {
                          const v = window.prompt("New start (YYYY-MM-DD HH:MM, your local time)");
                          const d = v && new Date(v.replace(" ", "T"));
                          if (d && !Number.isNaN(d.getTime())) run(() => sessionApi.reschedule(s.id, d.toISOString()))();
                        }}>Reschedule</button>
                        <button className="text-red-600" onClick={() => window.confirm("Cancel this interview?") && run(() => sessionApi.cancel(s.id))()}>Cancel</button>
                      </>
                    )}
                    {recruiter && s.status === "COMPLETED" && <Link className="text-indigo-600" to={`${base}/${s.id}/room`}>Notes and feedback</Link>}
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
