import { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { authApi } from "../../api/auth";
import { Alert, Button, TextField } from "../../components/ui";
import { useAuth } from "../../context/AuthContext";
import AuthLayout from "../../layouts/AuthLayout";
import { parseError } from "../../utils/errors";
import { homeFor } from "../../utils/roles";

export default function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [form, setForm] = useState({ email: "", password: "" });
  const [error, setError] = useState("");
  const [needsVerification, setNeedsVerification] = useState(false);
  const [info, setInfo] = useState("");
  const [loading, setLoading] = useState(false);

  const set = (e) => setForm((f) => ({ ...f, [e.target.name]: e.target.value }));

  async function onSubmit(e) {
    e.preventDefault();
    setError("");
    setInfo("");
    setNeedsVerification(false);
    setLoading(true);
    try {
      const user = await login(form.email, form.password);
      const from = location.state?.from;
      navigate(from && from.startsWith(homeFor(user.role)) ? from : homeFor(user.role), { replace: true });
    } catch (err) {
      const parsed = parseError(err);
      if (parsed.code === "email_not_verified") setNeedsVerification(true);
      setError(
        parsed.message ||
          (err.response?.status === 401 ? "Incorrect email or password." : "Could not sign in. Please try again.")
      );
    } finally {
      setLoading(false);
    }
  }

  async function resend() {
    try {
      const r = await authApi.resendVerification(form.email);
      setInfo(r.detail);
    } catch (err) {
      setError(parseError(err).message);
    }
  }

  return (
    <AuthLayout
      title="Welcome back"
      subtitle="Sign in to continue to your dashboard."
      footer={
        <>
          New here?{" "}
          <Link to="/register" className="font-medium text-indigo-600 hover:underline">
            Create an account
          </Link>
        </>
      }
    >
      <form onSubmit={onSubmit} className="space-y-4" noValidate>
        <Alert>{error}</Alert>
        {needsVerification && (
          <button type="button" onClick={resend} className="text-sm font-medium text-indigo-600 hover:underline">
            Resend verification email
          </button>
        )}
        <Alert kind="success">{info}</Alert>
        <TextField label="Email" name="email" type="email" autoComplete="email" required value={form.email} onChange={set} />
        <TextField
          label="Password"
          name="password"
          type="password"
          autoComplete="current-password"
          required
          value={form.password}
          onChange={set}
        />
        <div className="text-right">
          <Link to="/forgot-password" className="text-sm text-indigo-600 hover:underline">
            Forgot password?
          </Link>
        </div>
        <Button type="submit" loading={loading} className="w-full">
          Sign in
        </Button>
      </form>
    </AuthLayout>
  );
}
