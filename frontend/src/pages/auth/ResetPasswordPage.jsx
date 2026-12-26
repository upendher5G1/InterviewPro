import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { authApi } from "../../api/auth";
import { Alert, Button, TextField } from "../../components/ui";
import AuthLayout from "../../layouts/AuthLayout";
import { parseError } from "../../utils/errors";

export default function ResetPasswordPage() {
  const [params] = useSearchParams();
  const uid = params.get("uid");
  const token = params.get("token");
  const [form, setForm] = useState({ new_password: "", confirm: "" });
  const [errors, setErrors] = useState({});
  const [error, setError] = useState("");
  const [done, setDone] = useState("");
  const [loading, setLoading] = useState(false);

  const set = (e) => setForm((f) => ({ ...f, [e.target.name]: e.target.value }));
  const footer = <Link to="/login" className="font-medium text-indigo-600 hover:underline">Back to sign in</Link>;

  if (!uid || !token) {
    return (
      <AuthLayout title="Reset your password" footer={footer}>
        <Alert>This reset link is incomplete. Request a new one from the sign-in page.</Alert>
      </AuthLayout>
    );
  }

  async function onSubmit(e) {
    e.preventDefault();
    setError("");
    if (form.new_password !== form.confirm) {
      setErrors({ confirm: "Passwords do not match." });
      return;
    }
    setErrors({});
    setLoading(true);
    try {
      const r = await authApi.resetPassword({ uid, token, new_password: form.new_password });
      setDone(r.detail);
    } catch (err) {
      const p = parseError(err);
      setErrors({ new_password: p.fields.new_password });
      setError(p.fields.token || p.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <AuthLayout title="Choose a new password" footer={footer}>
      {done ? (
        <Alert kind="success">{done}</Alert>
      ) : (
        <form onSubmit={onSubmit} className="space-y-4" noValidate>
          <Alert>{error}</Alert>
          <TextField label="New password" name="new_password" type="password" autoComplete="new-password" required value={form.new_password} onChange={set} error={errors.new_password} />
          <TextField label="Confirm new password" name="confirm" type="password" autoComplete="new-password" required value={form.confirm} onChange={set} error={errors.confirm} />
          <Button type="submit" loading={loading} className="w-full">
            Update password
          </Button>
        </form>
      )}
    </AuthLayout>
  );
}
