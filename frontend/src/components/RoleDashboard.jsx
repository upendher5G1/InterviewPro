import { ShieldCheck, ShieldX } from "lucide-react";
import { useEffect, useState } from "react";
import { authApi } from "../api/auth";
import { useAuth } from "../context/AuthContext";
import { ROLE_LABEL } from "../utils/roles";
import { Alert, Button } from "./ui";

const AREAS = ["candidate", "recruiter", "admin"];

function AccessCheck({ area, ownArea }) {
  const [state, setState] = useState("loading");
  useEffect(() => {
    authApi
      .accessCheck(area)
      .then(() => setState("granted"))
      .catch((err) => setState(err.response?.status === 403 ? "denied" : "error"));
  }, [area]);

  const granted = state === "granted";
  const unexpected = state === "error" || (state !== "loading" && granted !== ownArea);
  return (
    <li className="flex items-center justify-between py-2 text-sm">
      <span className="capitalize text-slate-700">{area} area</span>
      <span
        className={`flex items-center gap-1 font-medium ${
          state === "loading" ? "text-slate-400" : unexpected ? "text-red-600" : granted ? "text-emerald-600" : "text-slate-500"
        }`}
      >
        {granted ? <ShieldCheck size={16} aria-hidden="true" /> : <ShieldX size={16} aria-hidden="true" />}
        {state === "loading" ? "Checking..." : granted ? "Allowed" : state === "denied" ? "Blocked (403)" : "Error"}
      </span>
    </li>
  );
}

export default function RoleDashboard({ intro }) {
  const { user } = useAuth();
  const [message, setMessage] = useState("");
  const [sending, setSending] = useState(false);

  async function resend() {
    setSending(true);
    try {
      const r = await authApi.resendVerification(user.email);
      setMessage(r.detail);
    } finally {
      setSending(false);
    }
  }

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-slate-900">Welcome, {user.first_name || user.email}</h1>
        <p className="mt-1 text-sm text-slate-500">{intro}</p>
      </div>

      {!user.is_email_verified && (
        <Alert kind="info">
          <p>Your email is not verified yet.</p>
          <Button variant="secondary" onClick={resend} loading={sending} className="mt-2">
            Resend verification email
          </Button>
          {message && <p className="mt-2">{message}</p>}
        </Alert>
      )}

      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <h2 className="text-base font-semibold text-slate-900">Your session</h2>
        <dl className="mt-3 grid gap-3 text-sm sm:grid-cols-3">
          <div>
            <dt className="text-slate-500">Role</dt>
            <dd className="font-medium text-slate-900">{ROLE_LABEL[user.role]}</dd>
          </div>
          <div>
            <dt className="text-slate-500">Email</dt>
            <dd className="break-all font-medium text-slate-900">{user.email}</dd>
          </div>
          <div>
            <dt className="text-slate-500">Email verified</dt>
            <dd className="font-medium text-slate-900">{user.is_email_verified ? "Yes" : "No"}</dd>
          </div>
        </dl>
      </section>

      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <h2 className="text-base font-semibold text-slate-900">Server-side access check</h2>
        <p className="mt-1 text-sm text-slate-500">
          Live requests to role-protected API endpoints. Only your own area should be allowed.
        </p>
        <ul className="mt-3 divide-y divide-slate-100">
          {AREAS.map((a) => (
            <AccessCheck key={a} area={a} ownArea={a.toUpperCase() === user.role} />
          ))}
        </ul>
      </section>
    </div>
  );
}
