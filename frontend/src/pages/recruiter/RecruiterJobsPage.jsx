import { useState } from "react";
import { jobApi, unwrap } from "../../api/endpoints";
import { Alert, Button, Card, Empty, Loadable, PageHeader, SelectField, StatusBadge, TextArea, TextField } from "../../components/ui";
import { useLoad } from "../../hooks/useLoad";
import { parseError } from "../../utils/errors";
import { titleCase } from "../../utils/format";

const EMPTY = { title: "", description: "", location: "", employment_type: "FULL_TIME", experience_min: 0, experience_max: "", status: "DRAFT", role: "", skills_text: "" };

function JobForm({ initial, roles, onSaved, onCancel }) {
  const [form, setForm] = useState(initial);
  const [errors, setErrors] = useState({});
  const [error, setError] = useState("");
  const set = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.value }));
  async function save(e) {
    e.preventDefault();
    const body = {
      title: form.title, description: form.description, location: form.location, employment_type: form.employment_type,
      experience_min: Number(form.experience_min || 0), experience_max: form.experience_max === "" ? null : Number(form.experience_max),
      status: form.status, role: form.role || null, skills: form.skills_text.split(",").map((s) => s.trim()).filter(Boolean),
    };
    try {
      if (form.id) await jobApi.update(form.id, body); else await jobApi.create(body);
      onSaved();
    } catch (err) { const p = parseError(err); setErrors(p.fields); setError(p.message); }
  }
  return (
    <Card title={form.id ? "Edit job" : "New job"} className="mb-4">
      <form onSubmit={save} className="space-y-3" noValidate>
        <Alert>{error}</Alert>
        <div className="grid gap-3 sm:grid-cols-2">
          <TextField label="Title" value={form.title} onChange={set("title")} error={errors.title} />
          <TextField label="Location" value={form.location} onChange={set("location")} error={errors.location} />
          <SelectField label="Type" value={form.employment_type} onChange={set("employment_type")} options={["FULL_TIME", "PART_TIME", "CONTRACT", "INTERNSHIP"].map((v) => ({ value: v, label: titleCase(v) }))} />
          <SelectField label="Status" value={form.status} onChange={set("status")} options={["DRAFT", "OPEN", "CLOSED"].map((v) => ({ value: v, label: titleCase(v) }))} />
          <TextField label="Min experience (years)" type="number" min="0" step="0.5" value={form.experience_min} onChange={set("experience_min")} error={errors.experience_min} />
          <TextField label="Max experience (years)" type="number" min="0" step="0.5" value={form.experience_max ?? ""} onChange={set("experience_max")} error={errors.experience_max} />
          <SelectField label="Interview role" value={form.role ?? ""} onChange={set("role")} error={errors.role} options={[{ value: "", label: "None" }, ...roles.map((r) => ({ value: r.id, label: r.name }))]} />
          <TextField label="Skills" value={form.skills_text} onChange={set("skills_text")} hint="Comma separated" />
        </div>
        <TextArea label="Description" rows={6} value={form.description} onChange={set("description")} error={errors.description} />
        <div className="flex gap-2"><Button type="submit">Save job</Button><Button type="button" variant="secondary" onClick={onCancel}>Cancel</Button></div>
      </form>
    </Card>
  );
}

export default function RecruiterJobsPage() {
  const jobs = useLoad(() => jobApi.list());
  const roles = useLoad(() => jobApi.roles());
  const [editing, setEditing] = useState(null);
  const [err, setErr] = useState("");
  async function remove(j) {
    if (!window.confirm(`Delete "${j.title}"?`)) return;
    try { await jobApi.remove(j.id); jobs.reload(); } catch (e) { setErr(parseError(e).message); }
  }
  return (
    <>
      <PageHeader title="Jobs" action={<Button onClick={() => setEditing({ ...EMPTY })}>New job</Button>} />
      <Alert>{err}</Alert>
      {editing && <JobForm initial={editing} roles={roles.data ?? []} onCancel={() => setEditing(null)} onSaved={() => { setEditing(null); jobs.reload(); }} />}
      <Loadable state={jobs}>
        {(data) => {
          const rows = unwrap(data);
          return rows.length === 0 ? <Empty>No jobs yet. Create your first posting.</Empty> : (
            <Card>
              <ul className="divide-y divide-slate-100">
                {rows.map((j) => (
                  <li key={j.id} className="flex flex-wrap items-center justify-between gap-2 py-3 text-sm">
                    <div><p className="font-medium text-slate-900">{j.title}</p><p className="text-slate-500">{j.location || "-"} - {j.applications_count} applications</p></div>
                    <div className="flex items-center gap-3">
                      <StatusBadge value={j.status} />
                      <button className="text-indigo-600" onClick={() => setEditing({ ...j, role: j.role ?? "", experience_max: j.experience_max ?? "", skills_text: "" })}>Edit</button>
                      <button className="text-red-600" onClick={() => remove(j)}>Delete</button>
                    </div>
                  </li>
                ))}
              </ul>
              <p className="mt-2 text-xs text-slate-400">When you edit, re-enter skills if you want to change them.</p>
            </Card>
          );
        }}
      </Loadable>
    </>
  );
}
