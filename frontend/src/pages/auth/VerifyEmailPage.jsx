import { useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { authApi } from "../../api/auth";
import { Alert } from "../../components/ui";
import AuthLayout from "../../layouts/AuthLayout";
import { parseError } from "../../utils/errors";

export default function VerifyEmailPage() {
  const [params] = useSearchParams();
  const token = params.get("token");
  const [state, setState] = useState({ status: token ? "loading" : "error", message: token ? "" : "This verification link is incomplete." });
  const started = useRef(false);

  useEffect(() => {
    if (!token || started.current) return;
    started.current = true;
    authApi
      .verifyEmail(token)
      .then((r) => setState({ status: "ok", message: r.detail }))
      .catch((err) => {
        const p = parseError(err);
        setState({ status: "error", message: p.fields.token || p.message || "Verification failed." });
      });
  }, [token]);

  return (
    <AuthLayout title="Email verification" footer={<Link to="/login" className="font-medium text-indigo-600 hover:underline">Go to sign in</Link>}>
      {state.status === "loading" && <p className="text-sm text-slate-500">Verifying your email...</p>}
      {state.status === "ok" && <Alert kind="success">{state.message}</Alert>}
      {state.status === "error" && <Alert>{state.message}</Alert>}
    </AuthLayout>
  );
}
