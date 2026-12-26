import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { interviewApi } from "../../api/endpoints";
import { Alert, Button, Card, Loadable, PageHeader, StatusBadge } from "../../components/ui";
import { useLoad } from "../../hooks/useLoad";
import { parseError } from "../../utils/errors";
import { fmtScore } from "../../utils/format";

export default function AttemptPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const state = useLoad(() => interviewApi.get(id), [id]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState("");

  async function begin(n, retry) {
    setError("");
    setBusy(`${n}`);
    try {
      await interviewApi.startRound(id, n, retry);
      navigate(`/candidate/interviews/${id}/rounds/${n}`);
    } catch (err) {
      setError(parseError(err).message || "Could not start the round.");
      state.reload();
    } finally {
      setBusy("");
    }
  }
  async function end() {
    if (!window.confirm("End this interview? You can start a new one later.")) return;
    try { await interviewApi.end(id); state.reload(); } catch (err) { setError(parseError(err).message); }
  }

  return (
    <Loadable state={state}>
      {(a) => (
        <>
          <PageHeader title={a.role.name} subtitle={`${a.experience_level?.toLowerCase() ?? ""} level interview`}
            action={<div className="flex items-center gap-2"><StatusBadge value={a.status} /><Link className="text-sm text-indigo-600" to={`/candidate/interviews/${a.id}/report`}>View report</Link></div>} />
          {a.ai_notice && <Alert kind="info">{a.ai_notice}</Alert>}
          <Alert>{error}</Alert>
          <div className="space-y-3">
            {a.rounds.map((r) => (
              <Card key={r.round_number}>
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <p className="font-semibold text-slate-900">Round {r.round_number}: {r.title}</p>
                    <p className="text-sm text-slate-500">
                      Pass mark {r.passing_score}% - up to {r.question_count} questions - {r.tries} {r.tries === 1 ? "try" : "tries"}
                      {r.best_score !== null && <> - best {fmtScore(r.best_score)}</>}
                    </p>
                  </div>
                  <div className="flex items-center gap-3">
                    <StatusBadge value={r.state} />
                    {a.status === "IN_PROGRESS" && r.state === "AVAILABLE" && <Button loading={busy === `${r.round_number}`} onClick={() => begin(r.round_number, false)}>Start</Button>}
                    {a.status === "IN_PROGRESS" && r.state === "IN_PROGRESS" && <Button onClick={() => navigate(`/candidate/interviews/${id}/rounds/${r.round_number}`)}>Continue</Button>}
                    {a.status === "IN_PROGRESS" && r.state === "FAILED" && <Button variant="secondary" loading={busy === `${r.round_number}`} onClick={() => begin(r.round_number, true)}>Retry with new questions</Button>}
                  </div>
                </div>
              </Card>
            ))}
          </div>
          {a.status === "IN_PROGRESS" && <button onClick={end} className="mt-4 text-sm text-red-600">End interview</button>}
        </>
      )}
    </Loadable>
  );
}
