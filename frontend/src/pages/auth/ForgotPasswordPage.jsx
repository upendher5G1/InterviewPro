import { useState } from "react";
import { Link } from "react-router-dom";
import { authApi } from "../../api/auth";
import { Alert, Button, TextField } from "../../components/ui";
import AuthLayout from "../../layouts/AuthLayout";
import { parseError } from "../../utils/errors";

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function onSubmit(e) {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const r = await authApi.forgotPassword(email);
      setMessage(r.detail);
    } catch (err) {
      setError(parseError(err).message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <AuthLayout
      title="Reset your password"
      subtitle="Enter your email and we will send a reset link."
      footer={<Link to="/login" className="font-medium text-indigo-600 hover:underline">Back to sign in</Link>}
    >
      <form onSubmit={onSubmit} className="space-y-4" noValidate>
        <Alert>{error}</Alert>
        <Alert kind="success">{message}</Alert>
        <TextField label="Email" name="email" type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
        <Button type="submit" loading={loading} className="w-full">
          Send reset link
        </Button>
      </form>
    </AuthLayout>
  );
}
