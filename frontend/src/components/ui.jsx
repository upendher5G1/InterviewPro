import { AlertCircle, CheckCircle2, Info, Loader2 } from "lucide-react";
import { useId } from "react";

export function Button({ children, loading = false, variant = "primary", className = "", ...props }) {
  const styles = {
    primary: "bg-indigo-600 text-white hover:bg-indigo-700 focus-visible:outline-indigo-600",
    secondary: "bg-white text-slate-700 border border-slate-300 hover:bg-slate-50 focus-visible:outline-slate-400",
    danger: "bg-red-600 text-white hover:bg-red-700 focus-visible:outline-red-600",
  };
  return (
    <button
      {...props}
      disabled={loading || props.disabled}
      className={`inline-flex items-center justify-center gap-2 rounded-lg px-4 py-2.5 text-sm font-medium transition
        focus-visible:outline-2 focus-visible:outline-offset-2 disabled:cursor-not-allowed disabled:opacity-60
        ${styles[variant]} ${className}`}
    >
      {loading && <Loader2 className="animate-spin" size={16} aria-hidden="true" />}
      {children}
    </button>
  );
}

export function TextField({ label, error, id, hint, ...props }) {
  const auto = useId();
  const fieldId = id ?? props.name ?? auto;
  return (
    <div>
      <label htmlFor={fieldId} className="mb-1 block text-sm font-medium text-slate-700">
        {label}
      </label>
      <input
        id={fieldId}
        aria-invalid={Boolean(error)}
        aria-describedby={error ? `${fieldId}-error` : hint ? `${fieldId}-hint` : undefined}
        {...props}
        className={`block w-full rounded-lg border px-3 py-2.5 text-sm text-slate-900 shadow-sm outline-none transition
          placeholder:text-slate-400 focus:ring-2 ${
            error ? "border-red-400 focus:ring-red-200" : "border-slate-300 focus:border-indigo-500 focus:ring-indigo-200"
          }`}
      />
      {hint && !error && (
        <p id={`${fieldId}-hint`} className="mt-1 text-xs text-slate-500">
          {hint}
        </p>
      )}
      {error && (
        <p id={`${fieldId}-error`} className="mt-1 text-xs text-red-600">
          {error}
        </p>
      )}
    </div>
  );
}

export function Alert({ kind = "error", children }) {
  if (!children) return null;
  const map = {
    error: { cls: "border-red-200 bg-red-50 text-red-800", Icon: AlertCircle },
    success: { cls: "border-emerald-200 bg-emerald-50 text-emerald-800", Icon: CheckCircle2 },
    info: { cls: "border-sky-200 bg-sky-50 text-sky-800", Icon: Info },
  };
  const { cls, Icon } = map[kind];
  return (
    <div role={kind === "error" ? "alert" : "status"} className={`flex gap-2 rounded-lg border p-3 text-sm ${cls}`}>
      <Icon size={18} className="mt-0.5 shrink-0" aria-hidden="true" />
      <div>{children}</div>
    </div>
  );
}

export function FullPageSpinner({ label = "Loading..." }) {
  return (
    <div className="flex min-h-screen items-center justify-center text-slate-500">
      <Loader2 className="mr-2 animate-spin" size={20} aria-hidden="true" /> {label}
    </div>
  );
}

// ---- shared building blocks used by the module pages -------------------------------------------------------
export function Card({ title, action, children, className = "" }) {
  return (
    <section className={`rounded-2xl border border-slate-200 bg-white p-5 shadow-sm ${className}`}>
      {(title || action) && (
        <div className="mb-3 flex items-center justify-between gap-3">
          {title && <h2 className="text-base font-semibold text-slate-900">{title}</h2>}
          {action}
        </div>
      )}
      {children}
    </section>
  );
}

export function PageHeader({ title, subtitle, action }) {
  return (
    <div className="mb-5 flex flex-wrap items-start justify-between gap-3">
      <div>
        <h1 className="text-2xl font-semibold text-slate-900">{title}</h1>
        {subtitle && <p className="mt-1 text-sm text-slate-500">{subtitle}</p>}
      </div>
      {action}
    </div>
  );
}

const BADGE = {
  green: "bg-emerald-50 text-emerald-700 ring-emerald-200",
  red: "bg-red-50 text-red-700 ring-red-200",
  amber: "bg-amber-50 text-amber-800 ring-amber-200",
  blue: "bg-sky-50 text-sky-700 ring-sky-200",
  slate: "bg-slate-100 text-slate-700 ring-slate-200",
  indigo: "bg-indigo-50 text-indigo-700 ring-indigo-200",
};
export function Badge({ children, tone = "slate" }) {
  return <span className={`inline-flex rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset ${BADGE[tone]}`}>{children}</span>;
}

export const STATE_TONE = {
  PASSED: "green", COMPLETED: "green", ACCEPTED: "green", SHORTLISTED: "green", PAID: "green", ACTIVE: "green", OPEN: "green",
  FAILED: "red", REJECTED: "red", CANCELLED: "red", DECLINED: "red", ABANDONED: "red", CLOSED: "red",
  IN_PROGRESS: "blue", LIVE: "blue", AVAILABLE: "indigo", SCHEDULED: "indigo", APPLIED: "indigo", PENDING: "amber",
  LOCKED: "slate", DRAFT: "slate", WITHDRAWN: "slate",
};
export const StatusBadge = ({ value }) => <Badge tone={STATE_TONE[value] ?? "slate"}>{String(value).replace(/_/g, " ").toLowerCase()}</Badge>;

export function Spinner({ label = "Loading..." }) {
  return (
    <div className="flex items-center gap-2 py-8 text-sm text-slate-500">
      <Loader2 className="animate-spin" size={18} aria-hidden="true" /> {label}
    </div>
  );
}

export function Loadable({ state, children }) {
  if (state.loading && !state.data) return <Spinner />;
  if (state.error && !state.data) return <Alert>{state.error}</Alert>;
  return children(state.data);
}

export function Empty({ children }) {
  return <p className="rounded-lg border border-dashed border-slate-300 p-6 text-center text-sm text-slate-500">{children}</p>;
}

export function SelectField({ label, id, options, error, ...props }) {
  const auto = useId();
  const fieldId = id ?? props.name ?? auto;
  return (
    <div>
      <label htmlFor={fieldId} className="mb-1 block text-sm font-medium text-slate-700">{label}</label>
      <select
        id={fieldId}
        {...props}
        className="block w-full rounded-lg border border-slate-300 bg-white px-3 py-2.5 text-sm text-slate-900 shadow-sm outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-200"
      >
        {options.map((o) => (
          <option key={o.value} value={o.value}>{o.label}</option>
        ))}
      </select>
      {error && <p className="mt-1 text-xs text-red-600">{error}</p>}
    </div>
  );
}

export function TextArea({ label, id, error, hint, rows = 4, ...props }) {
  const auto = useId();
  const fieldId = id ?? props.name ?? auto;
  return (
    <div>
      {label && <label htmlFor={fieldId} className="mb-1 block text-sm font-medium text-slate-700">{label}</label>}
      <textarea
        id={fieldId}
        rows={rows}
        {...props}
        className={`block w-full rounded-lg border px-3 py-2.5 text-sm text-slate-900 shadow-sm outline-none focus:ring-2 ${
          error ? "border-red-400 focus:ring-red-200" : "border-slate-300 focus:border-indigo-500 focus:ring-indigo-200"
        }`}
      />
      {hint && !error && <p className="mt-1 text-xs text-slate-500">{hint}</p>}
      {error && <p className="mt-1 text-xs text-red-600">{error}</p>}
    </div>
  );
}

export function Checkbox({ label, ...props }) {
  return (
    <label className="flex items-center gap-2 text-sm text-slate-700">
      <input type="checkbox" {...props} className="h-4 w-4 rounded border-slate-300 text-indigo-600" /> {label}
    </label>
  );
}

export function ProgressBar({ value, tone = "indigo" }) {
  const pct = Math.max(0, Math.min(100, value ?? 0));
  const color = tone === "green" ? "bg-emerald-500" : tone === "red" ? "bg-red-500" : "bg-indigo-600";
  return (
    <div className="h-2 w-full overflow-hidden rounded-full bg-slate-100" role="progressbar" aria-valuenow={pct} aria-valuemin={0} aria-valuemax={100}>
      <div className={`h-full ${color}`} style={{ width: `${pct}%` }} />
    </div>
  );
}

export function Modal({ title, onClose, children }) {
  return (
    <div className="fixed inset-0 z-40 flex items-center justify-center bg-slate-900/40 p-4" role="dialog" aria-modal="true" aria-label={title}>
      <div className="max-h-[90vh] w-full max-w-lg overflow-auto rounded-2xl bg-white p-5 shadow-xl">
        <div className="mb-3 flex items-center justify-between">
          <h2 className="text-base font-semibold text-slate-900">{title}</h2>
          <button onClick={onClose} className="rounded px-2 text-slate-500 hover:bg-slate-100" aria-label="Close">x</button>
        </div>
        {children}
      </div>
    </div>
  );
}

export function useConfirm() {
  return (message) => window.confirm(message);
}
