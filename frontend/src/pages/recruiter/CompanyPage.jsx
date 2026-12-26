import { useEffect, useState } from "react";
import { recruiterApi } from "../../api/endpoints";
import { Alert, Button, Card, PageHeader, Spinner, TextArea, TextField } from "../../components/ui";
import { parseError } from "../../utils/errors";

export default function CompanyPage() {
  const [form, setForm] = useState(null);
  const [exists, setExists] = useState(false);
  const [errors, setErrors] = useState({});
  const [msg, setMsg] = useState({ ok: "", err: "" });
  useEffect(() => {
    recruiterApi.company().then((c) => { setForm(c); setExists(true); })
      .catch((e) => { if (e.response?.status === 404) setForm({ name: "", website: "", industry: "", size: "", location: "", description: "" }); else setMsg({ ok: "", err: parseError(e).message }); });
  }, []);
  if (!form) return msg.err ? <Alert>{msg.err}</Alert> : <Spinner />;
  const set = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.value }));
  async function save(e) {
    e.preventDefault();
    try {
      const c = await recruiterApi.saveCompany({ name: form.name, website: form.website, industry: form.industry, size: form.size, location: form.location, description: form.description }, exists);
      setForm(c); setExists(true); setErrors({}); setMsg({ ok: "Company saved.", err: "" });
    } catch (err) { const p = parseError(err); setErrors(p.fields); setMsg({ ok: "", err: p.message }); }
  }
  return (
    <>
      <PageHeader title="Company" subtitle="Candidates see this on your job posts." />
      <Card>
        <form onSubmit={save} className="space-y-3" noValidate>
          <Alert>{msg.err}</Alert><Alert kind="success">{msg.ok}</Alert>
          <div className="grid gap-3 sm:grid-cols-2">
            <TextField label="Company name" value={form.name ?? ""} onChange={set("name")} error={errors.name} />
            <TextField label="Website" value={form.website ?? ""} onChange={set("website")} error={errors.website} />
            <TextField label="Industry" value={form.industry ?? ""} onChange={set("industry")} error={errors.industry} />
            <TextField label="Size" value={form.size ?? ""} onChange={set("size")} error={errors.size} />
            <TextField label="Location" value={form.location ?? ""} onChange={set("location")} error={errors.location} />
          </div>
          <TextArea label="Description" value={form.description ?? ""} onChange={set("description")} error={errors.description} />
          <Button type="submit">Save company</Button>
        </form>
      </Card>
    </>
  );
}
