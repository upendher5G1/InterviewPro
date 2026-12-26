import { useEffect, useState } from "react";
import { adminApi } from "../../api/endpoints";
import { Alert, Button, Card, Checkbox, Empty, Loadable, Modal, PageHeader, SelectField, Spinner, TextArea, TextField } from "../../components/ui";
import { useLoad } from "../../hooks/useLoad";
import { parseError } from "../../utils/errors";
import { fmtDateTime } from "../../utils/format";

const show = (v, type) => {
  if (v === null || v === undefined || v === "") return "-";
  if (type === "boolean") return v ? "yes" : "no";
  if (type === "datetime") return fmtDateTime(v);
  if (type === "json") return JSON.stringify(v).slice(0, 40);
  return String(v).slice(0, 60);
};

function RecordForm({ name, schema, record, onClose, onSaved }) {
  const editable = schema.fields.filter((f) => !f.read_only && f.name !== "label");
  const [form, setForm] = useState(() => Object.fromEntries(editable.map((f) => {
    const v = record?.[f.name];
    return [f.name, f.type === "json" ? JSON.stringify(v ?? (f.name.endsWith("s") ? [] : {}), null, 2) : v ?? (f.type === "boolean" ? false : "")];
  })));
  const [errors, setErrors] = useState({});
  const [error, setError] = useState("");
  const lookup = name === "platform-settings" ? record?.key : record?.id;

  async function save(e) {
    e.preventDefault();
    const body = {};
    try {
      editable.forEach((f) => {
        let v = form[f.name];
        if (f.type === "json") v = JSON.parse(v || "null");
        else if (f.type === "integer" || f.type === "number") v = v === "" ? null : Number(v);
        else if (f.type === "relation" && v === "") v = null;
        if (record || v !== "" ) body[f.name] = v;
      });
    } catch {
      return setError("One of the JSON fields is not valid JSON.");
    }
    try {
      if (record) await adminApi.update(name, lookup, body); else await adminApi.create(name, body);
      onSaved();
    } catch (err) { const p = parseError(err); setErrors(p.fields); setError(p.message || (p.fields.detail ?? "")); }
  }
  const set = (k, v) => setForm((f) => ({ ...f, [k]: v }));
  return (
    <Modal title={`${record ? "Edit" : "New"} ${schema.label.toLowerCase()}`} onClose={onClose}>
      <form onSubmit={save} className="space-y-3" noValidate>
        <Alert>{error}</Alert>
        {editable.map((f) => {
          const common = { label: f.name.replace(/_/g, " "), error: errors[f.name] };
          if (f.type === "boolean") return <Checkbox key={f.name} label={common.label} checked={!!form[f.name]} onChange={(e) => set(f.name, e.target.checked)} />;
          if (f.type === "choice") return <SelectField key={f.name} {...common} value={form[f.name]} onChange={(e) => set(f.name, e.target.value)} options={[{ value: "", label: "-" }, ...f.choices]} />;
          if (f.type === "json" || f.type === "text") return <TextArea key={f.name} {...common} rows={f.type === "json" ? 4 : 3} value={form[f.name]} onChange={(e) => set(f.name, e.target.value)} />;
          return <TextField key={f.name} {...common} type={f.type === "integer" || f.type === "number" ? "number" : "text"} value={form[f.name] ?? ""} onChange={(e) => set(f.name, e.target.value)}
            hint={f.type === "relation" ? `Reference to ${f.resource ?? "another record"} (its public id)` : undefined} />;
        })}
        <div className="flex gap-2"><Button type="submit">Save</Button><Button type="button" variant="secondary" onClick={onClose}>Cancel</Button></div>
      </form>
    </Modal>
  );
}

function ResourceTable({ name, meta }) {
  const schema = useLoad(() => adminApi.schema(name), [name]);
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [query, setQuery] = useState("");
  const list = useLoad(() => adminApi.list(name, { page, ...(query ? { search: query } : {}) }), [name, page, query]);
  const [editing, setEditing] = useState(undefined); // undefined closed, null new, object edit
  const [err, setErr] = useState("");
  useEffect(() => { setPage(1); setQuery(""); setSearch(""); setEditing(undefined); }, [name]);

  async function remove(r) {
    if (!window.confirm("Delete this record?")) return;
    setErr("");
    try { await adminApi.remove(name, name === "platform-settings" ? r.key : r.id); list.reload(); } catch (e) { setErr(parseError(e).message); }
  }
  if (!schema.data) return schema.error ? <Alert>{schema.error}</Alert> : <Spinner />;
  const s = schema.data;
  const cols = s.fields.filter((f) => f.type !== "json" && f.type !== "text" && f.name !== "id").slice(0, 7);
  const can = (m) => s.methods.includes(m);
  return (
    <Card title={s.label} action={can("create") && <Button onClick={() => setEditing(null)}>New</Button>}>
      {s.search && (
        <form onSubmit={(e) => { e.preventDefault(); setPage(1); setQuery(search); }} className="mb-3 flex gap-2">
          <div className="flex-1"><TextField label="Search" value={search} onChange={(e) => setSearch(e.target.value)} /></div><div className="self-end"><Button type="submit">Search</Button></div>
        </form>
      )}
      <Alert>{err}</Alert>
      <Loadable state={list}>
        {(d) => d.results.length === 0 ? <Empty>No records.</Empty> : (
          <>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead><tr className="text-slate-500">{cols.map((c) => <th key={c.name} className="whitespace-nowrap py-2 pr-3 font-medium">{c.name.replace(/_/g, " ")}</th>)}<th /></tr></thead>
                <tbody>{d.results.map((r) => (
                  <tr key={r.id ?? r.key} className="border-t border-slate-100">
                    {cols.map((c) => <td key={c.name} className="max-w-xs truncate py-2 pr-3">{show(r[c.name], c.type)}</td>)}
                    <td className="whitespace-nowrap py-2 text-right">
                      {can("partial_update") && <button className="mr-3 text-indigo-600" onClick={() => setEditing(r)}>Edit</button>}
                      {can("destroy") && <button className="text-red-600" onClick={() => remove(r)}>Delete</button>}
                    </td>
                  </tr>))}</tbody>
              </table>
            </div>
            <div className="mt-3 flex items-center justify-between text-sm text-slate-500">
              <span>{d.count} records</span>
              <span className="flex gap-3"><button disabled={!d.previous} onClick={() => setPage(page - 1)} className="disabled:opacity-40">Previous</button><button disabled={!d.next} onClick={() => setPage(page + 1)} className="disabled:opacity-40">Next</button></span>
            </div>
          </>
        )}
      </Loadable>
      {editing !== undefined && <RecordForm name={name} schema={s} record={editing} onClose={() => setEditing(undefined)} onSaved={() => { setEditing(undefined); list.reload(); }} />}
    </Card>
  );
}

export default function ManagePage() {
  const resources = useLoad(() => adminApi.resources());
  const [name, setName] = useState("users");
  return (
    <>
      <PageHeader title="Manage data" subtitle="Every change here is written to the audit log." />
      <Loadable state={resources}>
        {(list) => (
          <>
            <div className="mb-4 flex flex-wrap gap-2" role="tablist">
              {list.map((r) => (
                <button key={r.name} role="tab" aria-selected={name === r.name} onClick={() => setName(r.name)}
                  className={`rounded-lg px-3 py-1.5 text-sm font-medium ${name === r.name ? "bg-indigo-600 text-white" : "bg-white text-slate-700 ring-1 ring-slate-200 hover:bg-slate-50"}`}>{r.label}</button>
              ))}
            </div>
            <ResourceTable name={name} meta={list.find((r) => r.name === name)} />
          </>
        )}
      </Loadable>
    </>
  );
}
