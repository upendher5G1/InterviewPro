export const fmtDate = (v) => (v ? new Date(v).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" }) : "-");
export const fmtDateTime = (v) =>
  v ? new Date(v).toLocaleString(undefined, { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }) : "-";
export const fmtMoney = (minor, currency = "INR") =>
  new Intl.NumberFormat(undefined, { style: "currency", currency }).format((minor ?? 0) / 100);
export const fmtScore = (v) => (v === null || v === undefined ? "-" : `${Math.round(v * 10) / 10}%`);
export const fmtSize = (b) => (b > 1048576 ? `${(b / 1048576).toFixed(1)} MB` : `${Math.max(1, Math.round(b / 1024))} KB`);
export const titleCase = (s) => (s ?? "").toLowerCase().replace(/_/g, " ").replace(/^\w/, (c) => c.toUpperCase());
export const mmss = (s) => `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`;
