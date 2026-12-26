import { useEffect, useState } from "react";
import { candidateApi } from "../../api/endpoints";
import { Alert, Button, Card, Checkbox, Empty, Loadable, PageHeader, SelectField, TextArea, TextField } from "../../components/ui";
import { useLoad } from "../../hooks/useLoad";
import { parseError } from "../../utils/errors";
import { fmtDate } from "../../utils/format";

function BasicForm({ profile, onSaved }) {
  const [form, setForm] = useState({});
  const [msg, setMsg] = useState({ ok: "", err: "" });
  const [errors, setErrors] = useState({});
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    setForm({ ...profile, skills_text: (profile.skills ?? []).join(", ") });
  }, [profile]);
  const set = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.type === "checkbox" ? e.target.checked : e.target.value }));

  async function save(e) {
    e.preventDefault();
    setBusy(true);
    setMsg({ ok: "", err: "" });
    try {
      const body = {
        phone: form.phone, headline: form.headline, summary: form.summary, location: form.location,
        years_experience: form.years_experience === "" ? 0 : Number(form.years_experience),
        skills: form.skills_text.split(",").map((s) => s.trim()).filter(Boolean),
        linkedin_url: form.linkedin_url, github_url: form.github_url, portfolio_url: form.portfolio_url,
        is_discoverable: !!form.is_discoverable,
      };
      await candidateApi.updateProfile(body);
      setErrors({});
      setMsg({ ok: "Profile saved.", err: "" });
      onSaved();
    } catch (err) {
      const p = parseError(err);
      setErrors(p.fields);
      setMsg({ ok: "", err: p.message || "Please fix the highlighted fields." });
    } finally {
      setBusy(false);
    }
  }
  return (
    <form onSubmit={save} className="space-y-3" noValidate>
      <Alert>{msg.err}</Alert>
      <Alert kind="success">{msg.ok}</Alert>
      <div className="grid gap-3 sm:grid-cols-2">
        <TextField label="Headline" value={form.headline ?? ""} onChange={set("headline")} error={errors.headline} />
        <TextField label="Location" value={form.location ?? ""} onChange={set("location")} error={errors.location} />
        <TextField label="Phone" value={form.phone ?? ""} onChange={set("phone")} error={errors.phone} />
        <TextField label="Years of experience" type="number" min="0" step="0.5" value={form.years_experience ?? ""} onChange={set("years_experience")} error={errors.years_experience}
          hint={profile.experience_level ? `Experience level: ${profile.experience_level.toLowerCase()}` : undefined} />
      </div>
      <TextArea label="Summary" rows={3} value={form.summary ?? ""} onChange={set("summary")} error={errors.summary} />
      <TextField label="Skills" value={form.skills_text ?? ""} onChange={set("skills_text")} hint="Comma separated" error={errors.skills} />
      <div className="grid gap-3 sm:grid-cols-3">
        <TextField label="LinkedIn URL" value={form.linkedin_url ?? ""} onChange={set("linkedin_url")} error={errors.linkedin_url} />
        <TextField label="GitHub URL" value={form.github_url ?? ""} onChange={set("github_url")} error={errors.github_url} />
        <TextField label="Portfolio URL" value={form.portfolio_url ?? ""} onChange={set("portfolio_url")} error={errors.portfolio_url} />
      </div>
      <Checkbox label="Let recruiters find my profile" checked={!!form.is_discoverable} onChange={set("is_discoverable")} />
      <Button type="submit" loading={busy}>Save profile</Button>
    </form>
  );
}

function ListSection({ title, items, render, fields, initial, onAdd, onDelete, fmtLabel }) {
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState(initial);
  const [err, setErr] = useState("");
  async function add(e) {
    e.preventDefault();
    setErr("");
    try {
      const body = Object.fromEntries(Object.entries(form).filter(([, v]) => v !== "" && v !== null));
      await onAdd(body);
      setForm(initial);
      setOpen(false);
    } catch (error) {
      const p = parseError(error);
      setErr(p.message || Object.values(p.fields).join(" "));
    }
  }
  return (
    <Card title={title} action={<Button variant="secondary" onClick={() => setOpen(!open)}>{open ? "Cancel" : "Add"}</Button>}>
      {open && (
        <form onSubmit={add} className="mb-4 space-y-3 rounded-lg bg-slate-50 p-3" noValidate>
          <Alert>{err}</Alert>
          <div className="grid gap-3 sm:grid-cols-2">
            {fields.map((f) => f.type === "checkbox" ? (
              <Checkbox key={f.name} label={f.label} checked={!!form[f.name]} onChange={(e) => setForm({ ...form, [f.name]: e.target.checked })} />
            ) : (
              <TextField key={f.name} label={f.label} type={f.type ?? "text"} value={form[f.name] ?? ""} onChange={(e) => setForm({ ...form, [f.name]: e.target.value })} />
            ))}
          </div>
          <Button type="submit">Save</Button>
        </form>
      )}
      {items.length === 0 ? <Empty>Nothing added yet.</Empty> : (
        <ul className="divide-y divide-slate-100">
          {items.map((it) => (
            <li key={it.id} className="flex items-start justify-between gap-3 py-2 text-sm">
              <div>{render(it)}</div>
              <button className="text-xs text-red-600" onClick={() => window.confirm(`Delete this ${fmtLabel}?`) && onDelete(it.id)}>Delete</button>
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}

export default function ProfilePage() {
  const state = useLoad(() => candidateApi.profile());
  return (
    <>
      <PageHeader title="Profile" subtitle="A complete profile helps recruiters and sharpens your interview questions." />
      <Loadable state={state}>
        {(p) => (
          <div className="space-y-4">
            <Card title={`Basics - ${p.completeness?.percent ?? 0}% complete`}><BasicForm profile={p} onSaved={state.reload} /></Card>
            <ListSection
              title="Education" fmtLabel="entry" items={p.education ?? []}
              initial={{ institution: "", degree: "", field_of_study: "", start_year: "", end_year: "", grade: "" }}
              fields={[{ name: "institution", label: "Institution" }, { name: "degree", label: "Degree" }, { name: "field_of_study", label: "Field of study" },
                { name: "grade", label: "Grade" }, { name: "start_year", label: "Start year", type: "number" }, { name: "end_year", label: "End year", type: "number" }]}
              render={(e) => <><p className="font-medium">{e.degree} - {e.institution}</p><p className="text-slate-500">{e.field_of_study} {e.start_year}-{e.end_year}</p></>}
              onAdd={async (b) => { await candidateApi.addEducation(b); state.reload(); }}
              onDelete={async (id) => { await candidateApi.deleteEducation(id); state.reload(); }}
            />
            <ListSection
              title="Experience" fmtLabel="entry" items={p.experience ?? []}
              initial={{ company_name: "", title: "", start_date: "", end_date: "", is_current: false, description: "" }}
              fields={[{ name: "company_name", label: "Company" }, { name: "title", label: "Title" }, { name: "start_date", label: "Start date", type: "date" },
                { name: "end_date", label: "End date", type: "date" }, { name: "is_current", label: "I currently work here", type: "checkbox" }, { name: "description", label: "Description" }]}
              render={(x) => <><p className="font-medium">{x.title} - {x.company_name}</p><p className="text-slate-500">{fmtDate(x.start_date)} to {x.is_current ? "present" : fmtDate(x.end_date)}</p></>}
              onAdd={async (b) => { await candidateApi.addExperience(b); state.reload(); }}
              onDelete={async (id) => { await candidateApi.deleteExperience(id); state.reload(); }}
            />
          </div>
        )}
      </Loadable>
    </>
  );
}
