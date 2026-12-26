import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { privacyApi } from "../../api/endpoints";
import { Alert, Button, TextField } from "../../components/ui";
import { useAuth } from "../../context/AuthContext";
import { parseError } from "../../utils/errors";

function ProfileForm() {
  const { user, updateProfile } = useAuth();
  const [form, setForm] = useState({ first_name: user.first_name, last_name: user.last_name });
  const [errors, setErrors] = useState({});
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function onSubmit(e) {
    e.preventDefault();
    setMessage("");
    setError("");
    setLoading(true);
    try {
      await updateProfile(form);
      setErrors({});
      setMessage("Profile updated.");
    } catch (err) {
      const p = parseError(err);
      setErrors(p.fields);
      setError(p.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <form onSubmit={onSubmit} className="space-y-4" noValidate>
      <h2 className="text-base font-semibold text-slate-900">Profile</h2>
      <Alert>{error}</Alert>
      <Alert kind="success">{message}</Alert>
      <TextField label="Email" name="email" value={user.email} readOnly disabled hint="Email cannot be changed here." />
      <div className="grid gap-3 sm:grid-cols-2">
        <TextField label="First name" name="first_name" value={form.first_name} onChange={(e) => setForm({ ...form, first_name: e.target.value })} error={errors.first_name} />
        <TextField label="Last name" name="last_name" value={form.last_name} onChange={(e) => setForm({ ...form, last_name: e.target.value })} error={errors.last_name} />
      </div>
      <Button type="submit" loading={loading}>Save changes</Button>
    </form>
  );
}

function PasswordForm() {
  const { changePassword } = useAuth();
  const [form, setForm] = useState({ old_password: "", new_password: "", confirm: "" });
  const [errors, setErrors] = useState({});
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const set = (e) => setForm((f) => ({ ...f, [e.target.name]: e.target.value }));

  async function onSubmit(e) {
    e.preventDefault();
    setMessage("");
    setError("");
    if (form.new_password !== form.confirm) {
      setErrors({ confirm: "Passwords do not match." });
      return;
    }
    setErrors({});
    setLoading(true);
    try {
      const r = await changePassword({ old_password: form.old_password, new_password: form.new_password });
      setMessage(r.detail);
      setForm({ old_password: "", new_password: "", confirm: "" });
    } catch (err) {
      const p = parseError(err);
      setErrors(p.fields);
      setError(p.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <form onSubmit={onSubmit} className="space-y-4" noValidate>
      <h2 className="text-base font-semibold text-slate-900">Change password</h2>
      <Alert>{error}</Alert>
      <Alert kind="success">{message}</Alert>
      <TextField label="Current password" name="old_password" type="password" autoComplete="current-password" value={form.old_password} onChange={set} error={errors.old_password} />
      <TextField label="New password" name="new_password" type="password" autoComplete="new-password" value={form.new_password} onChange={set} error={errors.new_password} />
      <TextField label="Confirm new password" name="confirm" type="password" autoComplete="new-password" value={form.confirm} onChange={set} error={errors.confirm} />
      <Button type="submit" loading={loading}>Update password</Button>
    </form>
  );
}

function PrivacySection() {
  const { logout } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState({ password: "", confirm: "" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function onDelete(e) {
    e.preventDefault();
    setError("");
    if (!window.confirm("Permanently delete your account and data? This cannot be undone.")) return;
    setBusy(true);
    try {
      await privacyApi.deleteAccount(form.password, form.confirm);
      await logout().catch(() => {});
      navigate("/login", { replace: true });
    } catch (err) {
      const p = parseError(err);
      setError(p.message || Object.values(p.fields).join(" "));
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="space-y-4">
      <h2 className="text-base font-semibold text-slate-900">Your data</h2>
      <p className="text-sm text-slate-600">Download a copy of the personal data we hold about you (JSON).</p>
      <Button variant="secondary" onClick={() => privacyApi.exportData().catch((e) => setError(parseError(e).message))}>Download my data</Button>
      <form onSubmit={onDelete} className="space-y-3 border-t border-slate-100 pt-4" noValidate>
        <h3 className="text-sm font-semibold text-red-700">Delete account</h3>
        <p className="text-sm text-slate-600">This removes your profile, resumes, interviews and recordings. Type DELETE and your password to confirm.</p>
        <Alert>{error}</Alert>
        <TextField label="Password" type="password" autoComplete="current-password" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} />
        <TextField label='Type "DELETE"' value={form.confirm} onChange={(e) => setForm({ ...form, confirm: e.target.value })} />
        <Button type="submit" variant="danger" loading={busy} disabled={form.confirm !== "DELETE" || !form.password}>Delete my account</Button>
      </form>
    </div>
  );
}

export default function AccountPage() {
  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <h1 className="text-2xl font-semibold text-slate-900">Account</h1>
      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <ProfileForm />
      </section>
      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <PasswordForm />
      </section>
      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <PrivacySection />
      </section>
    </div>
  );
}
