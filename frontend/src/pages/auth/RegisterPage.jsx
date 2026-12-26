import { useState } from "react";
import { Link } from "react-router-dom";
import { authApi } from "../../api/auth";
import { Alert, Button, TextField } from "../../components/ui";
import AuthLayout from "../../layouts/AuthLayout";
import { parseError } from "../../utils/errors";

const ROLES = [
  { value: "CANDIDATE", title: "Candidate", text: "Practice and take interviews" },
  { value: "RECRUITER", title: "Recruiter", text: "Hire and interview candidates" },
];

export default function RegisterPage() {
  const [form, setForm] = useState({
    first_name: "",
    last_name: "",
    email: "",
    password: "",
    confirm: "",
    role: "CANDIDATE",
  });
  const [errors, setErrors] = useState({});
  const [error, setError] = useState("");
  const [done, setDone] = useState(null);
  const [loading, setLoading] = useState(false);

  const set = (e) => setForm((f) => ({ ...f, [e.target.name]: e.target.value }));

  async function onSubmit(e) {
    e.preventDefault();
    setError("");
    if (form.password !== form.confirm) {
      setErrors({ confirm: "Passwords do not match." });
      return;
    }
    setErrors({});
    setLoading(true);
    try {
      const { confirm, ...payload } = form;
      void confirm;
      const data = await authApi.register(payload);
      setDone(data.user.email);
    } catch (err) {
      const parsed = parseError(err);
      setErrors(parsed.fields);
      setError(parsed.message);
    } finally {
      setLoading(false);
    }
  }

  if (done) {
    return (
      <AuthLayout title="Check your email" footer={<Link to="/login" className="font-medium text-indigo-600 hover:underline">Back to sign in</Link>}>
        <Alert kind="success">
          We sent a verification link to <strong>{done}</strong>. Open it to activate your account.
        </Alert>
      </AuthLayout>
    );
  }

  return (
    <AuthLayout
      title="Create your account"
      subtitle="Choose how you will use InterviewPro AI."
      footer={
        <>
          Already registered?{" "}
          <Link to="/login" className="font-medium text-indigo-600 hover:underline">
            Sign in
          </Link>
        </>
      }
    >
      <form onSubmit={onSubmit} className="space-y-4" noValidate>
        <Alert>{error}</Alert>
        <fieldset>
          <legend className="mb-1 text-sm font-medium text-slate-700">I am a</legend>
          <div className="grid grid-cols-2 gap-3">
            {ROLES.map((r) => (
              <label
                key={r.value}
                className={`cursor-pointer rounded-lg border p-3 text-sm transition ${
                  form.role === r.value ? "border-indigo-500 bg-indigo-50" : "border-slate-300 hover:bg-slate-50"
                }`}
              >
                <input type="radio" name="role" value={r.value} checked={form.role === r.value} onChange={set} className="sr-only" />
                <span className="block font-medium text-slate-900">{r.title}</span>
                <span className="block text-xs text-slate-500">{r.text}</span>
              </label>
            ))}
          </div>
          {errors.role && <p className="mt-1 text-xs text-red-600">{errors.role}</p>}
        </fieldset>
        <div className="grid grid-cols-2 gap-3">
          <TextField label="First name" name="first_name" autoComplete="given-name" required value={form.first_name} onChange={set} error={errors.first_name} />
          <TextField label="Last name" name="last_name" autoComplete="family-name" required value={form.last_name} onChange={set} error={errors.last_name} />
        </div>
        <TextField label="Email" name="email" type="email" autoComplete="email" required value={form.email} onChange={set} error={errors.email} />
        <TextField
          label="Password"
          name="password"
          type="password"
          autoComplete="new-password"
          required
          value={form.password}
          onChange={set}
          error={errors.password}
          hint="At least 8 characters. Avoid common or all-numeric passwords."
        />
        <TextField label="Confirm password" name="confirm" type="password" autoComplete="new-password" required value={form.confirm} onChange={set} error={errors.confirm} />
        <Button type="submit" loading={loading} className="w-full">
          Create account
        </Button>
      </form>
    </AuthLayout>
  );
}
