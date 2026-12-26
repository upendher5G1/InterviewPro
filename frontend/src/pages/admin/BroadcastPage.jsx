import { useState } from "react";
import { adminApi } from "../../api/endpoints";
import { Alert, Button, Card, PageHeader, SelectField, TextArea, TextField } from "../../components/ui";
import { parseError } from "../../utils/errors";

export default function BroadcastPage() {
  const [form, setForm] = useState({ title: "", body: "", audience: "ALL" });
  const [msg, setMsg] = useState({ ok: "", err: "" });
  const [errors, setErrors] = useState({});
  async function send(e) {
    e.preventDefault();
    if (!window.confirm(`Send this announcement to ${form.audience === "ALL" ? "all active users" : `all active ${form.audience.toLowerCase()}s`}? This cannot be undone.`)) return;
    try {
      const r = await adminApi.broadcast(form);
      setMsg({ ok: `Sent to ${r.recipients} users.`, err: "" });
      setErrors({});
      setForm({ title: "", body: "", audience: "ALL" });
    } catch (err) { const p = parseError(err); setErrors(p.fields); setMsg({ ok: "", err: p.message }); }
  }
  return (
    <>
      <PageHeader title="Announcements" subtitle="Sends an in-app notification to every active user in the chosen group." />
      <Card>
        <form onSubmit={send} className="space-y-3" noValidate>
          <Alert>{msg.err}</Alert><Alert kind="success">{msg.ok}</Alert>
          <SelectField label="Audience" value={form.audience} onChange={(e) => setForm({ ...form, audience: e.target.value })}
            options={[{ value: "ALL", label: "Everyone" }, { value: "CANDIDATE", label: "Candidates" }, { value: "RECRUITER", label: "Recruiters" }]} />
          <TextField label="Title" value={form.title} maxLength={200} onChange={(e) => setForm({ ...form, title: e.target.value })} error={errors.title} />
          <TextArea label="Message" rows={3} maxLength={500} value={form.body} onChange={(e) => setForm({ ...form, body: e.target.value })} error={errors.body} />
          <Button type="submit">Send announcement</Button>
        </form>
      </Card>
    </>
  );
}
