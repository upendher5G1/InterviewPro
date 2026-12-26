import { useEffect, useState } from "react";
import { Routes, Route } from "react-router-dom";
import { CheckCircle2, XCircle, Loader2 } from "lucide-react";
import api from "./api/client";

function StatusRow({ label, value }) {
  const ok = value === "ok";
  return (
    <div className="flex items-center justify-between py-2">
      <span className="text-slate-600 capitalize">{label}</span>
      <span className={`flex items-center gap-1 font-medium ${ok ? "text-emerald-600" : "text-red-600"}`}>
        {ok ? <CheckCircle2 size={18} /> : <XCircle size={18} />}
        {value}
      </span>
    </div>
  );
}

function StatusPage() {
  const [state, setState] = useState({ loading: true, data: null, error: null });

  useEffect(() => {
    api
      .get("/health/")
      .then((res) => setState({ loading: false, data: res.data, error: null }))
      .catch((err) =>
        setState({
          loading: false,
          data: err.response?.data ?? null,
          error: err.response ? "Backend reported a problem" : "Cannot reach the backend",
        })
      );
  }, []);

  return (
    <main className="min-h-screen bg-slate-50 flex items-center justify-center p-4">
      <div className="w-full max-w-md bg-white rounded-2xl shadow-sm border border-slate-200 p-6">
        <h1 className="text-2xl font-semibold text-slate-900">InterviewPro AI</h1>
        <p className="text-sm text-slate-500 mb-4">Phase 1: system status</p>
        {state.loading && (
          <div className="flex items-center gap-2 text-slate-500">
            <Loader2 className="animate-spin" size={18} /> Checking backend...
          </div>
        )}
        {state.error && <p className="text-red-600 mb-2">{state.error}</p>}
        {state.data?.checks &&
          Object.entries(state.data.checks).map(([k, v]) => <StatusRow key={k} label={k} value={v} />)}
      </div>
    </main>
  );
}

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<StatusPage />} />
    </Routes>
  );
}
