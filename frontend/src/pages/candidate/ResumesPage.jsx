import { useRef, useState } from "react";
import { resumeApi } from "../../api/endpoints";
import { Alert, Button, Card, Empty, Loadable, Modal, PageHeader, StatusBadge } from "../../components/ui";
import { useLoad } from "../../hooks/useLoad";
import { parseError } from "../../utils/errors";
import { fmtDate, fmtSize } from "../../utils/format";

export default function ResumesPage() {
  const state = useLoad(() => resumeApi.list());
  const input = useRef(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [preview, setPreview] = useState(null);

  async function upload(e) {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    setBusy(true);
    setError("");
    try {
      await resumeApi.upload(file);
      state.reload();
    } catch (err) {
      const p = parseError(err);
      setError(p.message || Object.values(p.fields).join(" "));
    } finally {
      setBusy(false);
    }
  }
  const run = (fn) => async () => {
    setError("");
    try { await fn(); state.reload(); } catch (err) { setError(parseError(err).message); }
  };

  return (
    <>
      <PageHeader title="Resumes" subtitle="A processed primary resume is required before you can start an AI interview. PDF or DOCX."
        action={<><input ref={input} type="file" accept=".pdf,.docx" className="hidden" onChange={upload} aria-label="Upload resume" />
          <Button loading={busy} onClick={() => input.current.click()}>Upload resume</Button></>} />
      <Alert>{error}</Alert>
      <Loadable state={state}>
        {(items) => (
          <Card>
            {items.length === 0 ? <Empty>No resume yet. Upload one to unlock interviews.</Empty> : (
              <ul className="divide-y divide-slate-100">
                {items.map((r) => (
                  <li key={r.id} className="flex flex-wrap items-center justify-between gap-2 py-3 text-sm">
                    <div>
                      <p className="font-medium text-slate-900">{r.original_name} {r.is_primary && <span className="ml-1 text-xs text-indigo-600">primary</span>}</p>
                      <p className="text-slate-500">{fmtSize(r.size_bytes)} - {fmtDate(r.created_at)} {r.error && <span className="text-red-600"> - {r.error}</span>}</p>
                    </div>
                    <div className="flex items-center gap-3">
                      <StatusBadge value={r.status} />
                      {r.has_text && <button className="text-indigo-600" onClick={async () => setPreview(await resumeApi.preview(r.id))}>Preview</button>}
                      {!r.is_primary && <button className="text-indigo-600" onClick={run(() => resumeApi.setPrimary(r.id))}>Make primary</button>}
                      <button className="text-red-600" onClick={() => window.confirm("Delete this resume?") && run(() => resumeApi.remove(r.id))()}>Delete</button>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </Card>
        )}
      </Loadable>
      {preview && (
        <Modal title="Extracted text" onClose={() => setPreview(null)}>
          <pre className="whitespace-pre-wrap text-xs text-slate-700">{preview.text ?? preview.extracted_text ?? JSON.stringify(preview, null, 2)}</pre>
        </Modal>
      )}
    </>
  );
}
