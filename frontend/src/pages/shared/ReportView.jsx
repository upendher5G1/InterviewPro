import { useState } from "react";
import { recruiterApi } from "../../api/endpoints";
import { Alert, Badge, Button, Card, ProgressBar, StatusBadge, TextField } from "../../components/ui";
import { parseError } from "../../utils/errors";
import { fmtScore } from "../../utils/format";

function Override({ q, onChanged }) {
  const [open, setOpen] = useState(false);
  const [score, setScore] = useState(q.final_score ?? "");
  const [reason, setReason] = useState("");
  const [err, setErr] = useState("");
  async function save(e) {
    e.preventDefault();
    setErr("");
    try {
      await recruiterApi.override(q.answer_id, Number(score), reason);
      setOpen(false);
      onChanged();
    } catch (error) {
      const p = parseError(error);
      setErr(p.message || Object.values(p.fields).join(" "));
    }
  }
  async function clear() {
    try { await recruiterApi.clearOverride(q.answer_id); onChanged(); } catch (error) { setErr(parseError(error).message); }
  }
  return (
    <div className="mt-2">
      {q.overridden && <p className="text-xs text-amber-700">Overridden by {q.override.by}: {q.override.reason} <button onClick={clear} className="ml-2 underline">Remove override</button></p>}
      {!open ? <button className="text-xs text-indigo-600" onClick={() => setOpen(true)}>Override score</button> : (
        <form onSubmit={save} className="mt-1 grid gap-2 sm:grid-cols-[100px_1fr_auto]">
          <TextField label="Score" type="number" min="0" max="100" value={score} onChange={(e) => setScore(e.target.value)} />
          <TextField label="Reason (recorded in the audit log)" value={reason} onChange={(e) => setReason(e.target.value)} />
          <div className="self-end"><Button type="submit">Save</Button></div>
        </form>
      )}
      <Alert>{err}</Alert>
    </div>
  );
}

function Question({ q, recruiter, onChanged }) {
  const fb = q.feedback;
  return (
    <li className="py-3 text-sm">
      <div className="flex items-start justify-between gap-3">
        <p className="font-medium text-slate-900">{q.order}. {q.text}</p>
        {q.answered && <span className="shrink-0">{fmtScore(q.final_score)}</span>}
      </div>
      {!q.answered ? <p className="text-slate-500">Not answered.</p> : (
        <div className="mt-1 space-y-1 text-slate-700">
          {q.skipped && <Badge tone="amber">skipped</Badge>} {q.timed_out && <Badge tone="amber">timed out</Badge>}
          {q.answer_text && <p className="whitespace-pre-line rounded bg-slate-50 p-2">{q.answer_text}</p>}
          {q.selected_option && <p>Selected: <b className="uppercase">{q.selected_option}</b> {q.correct_option && <span className="text-slate-500">(correct: {q.correct_option.toUpperCase()})</span>}</p>}
          {q.code && <pre className="overflow-auto rounded bg-slate-900 p-2 text-xs text-slate-100">{q.code}</pre>}
          {fb?.explanation && <p><b>Feedback:</b> {fb.explanation}</p>}
          {fb?.missing_concepts?.length > 0 && <p><b>Missing:</b> {fb.missing_concepts.join(", ")}</p>}
          {fb?.improved_answer && <details><summary className="cursor-pointer text-indigo-600">Model answer</summary><p className="mt-1 whitespace-pre-line">{fb.improved_answer}</p></details>}
          <p className="text-xs text-slate-400">Scored by: {fb?.evaluator}{fb?.fallback ? " (provider unavailable, offline fallback)" : ""}</p>
          {recruiter && q.answer_id && <Override q={q} onChanged={onChanged} />}
        </div>
      )}
    </li>
  );
}

export default function ReportView({ report, recruiter = false, onChanged, onPdf }) {
  const f = report.final;
  return (
    <div className="space-y-4">
      <Card title={`${report.role} - ${report.experience_level?.toLowerCase()} level`} action={<Button variant="secondary" onClick={onPdf}>Download PDF</Button>}>
        <p className="text-sm text-slate-500">{recruiter && <>{report.candidate} - </>}<StatusBadge value={report.status} /></p>
        {f ? (
          <div className="mt-3 space-y-2 text-sm">
            <p className="text-3xl font-semibold">{fmtScore(f.overall_score)} <Badge tone={f.passed ? "green" : "red"}>{f.passed ? "passed" : "not passed"}</Badge></p>
            <p>{f.summary}</p>
            {f.strengths?.length > 0 && <p><b>Strengths:</b> {f.strengths.join("; ")}</p>}
            {f.weaknesses?.length > 0 && <p><b>Weaknesses:</b> {f.weaknesses.join("; ")}</p>}
            <p className="text-xs text-slate-400">Evaluator: {f.evaluator}</p>
          </div>
        ) : <p className="mt-2 text-sm text-slate-500">The final evaluation appears when every round is passed.</p>}
        <p className="mt-3 rounded bg-slate-50 p-2 text-xs text-slate-500">{report.evaluation_basis}</p>
      </Card>
      {report.rounds.map((r) => (
        <Card key={r.round_number} title={`Round ${r.round_number}: ${r.title}`} action={<StatusBadge value={r.state} />}>
          <p className="text-sm text-slate-500">Best {fmtScore(r.best_score)} / pass mark {r.passing_score}% - tries: {r.tries.map((t) => `#${t.try_number} ${fmtScore(t.score)}`).join(", ") || "none"}</p>
          {r.best_score !== null && <div className="my-2"><ProgressBar value={r.best_score} tone={r.state === "PASSED" ? "green" : "red"} /></div>}
          {r.evaluation && <p className="text-sm">{r.evaluation.summary}</p>}
          {r.questions.length > 0 && <ul className="mt-2 divide-y divide-slate-100">{r.questions.map((q) => <Question key={q.id} q={q} recruiter={recruiter} onChanged={onChanged} />)}</ul>}
        </Card>
      ))}
      {report.study_plan?.length > 0 && <Card title="Study plan"><ul className="list-disc pl-5 text-sm">{report.study_plan.map((t) => <li key={t}>{t}</li>)}</ul></Card>}
      {report.comparison && (
        <Card title="Compared with your previous attempt">
          <ul className="text-sm">{report.comparison.rounds.map((r) => <li key={r.round_number}>Round {r.round_number}: {fmtScore(r.previous)} {"->"} {fmtScore(r.current)} {r.change !== null && <b className={r.change >= 0 ? "text-emerald-700" : "text-red-600"}>({r.change >= 0 ? "+" : ""}{r.change})</b>}</li>)}</ul>
        </Card>
      )}
    </div>
  );
}
