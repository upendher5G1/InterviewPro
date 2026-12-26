import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Mic, Square, Volume2 } from "lucide-react";
import { interviewApi } from "../../api/endpoints";
import { openSocket } from "../../api/ws";
import CapabilityBanner from "../../components/CapabilityBanner";
import { Alert, Badge, Button, Card, ProgressBar, Spinner, TextArea } from "../../components/ui";
import { useLoad } from "../../hooks/useLoad";
import { useSpeech } from "../../hooks/useSpeech";
import { parseError } from "../../utils/errors";
import { fmtScore, mmss } from "../../utils/format";

function Timer({ seconds, onExpire, resetKey }) {
  const [left, setLeft] = useState(seconds);
  useEffect(() => setLeft(seconds), [seconds, resetKey]);
  useEffect(() => {
    if (left === null || left === undefined) return undefined;
    if (left <= 0) {
      const t = setTimeout(onExpire, 800);
      return () => clearTimeout(t);
    }
    const t = setTimeout(() => setLeft((s) => s - 1), 1000);
    return () => clearTimeout(t);
  }, [left, onExpire]);
  if (left === null || left === undefined) return null;
  return <span className={`font-mono text-sm ${left < 20 ? "text-red-600" : "text-slate-600"}`} aria-label="Time left for this question">{mmss(Math.max(0, left))}</span>;
}

function CodePanel({ q, attemptId, round, code, setCode, language }) {
  const [out, setOut] = useState(null);
  const [stdin, setStdin] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  async function run(custom) {
    setBusy(true);
    setErr("");
    setOut(null);
    try {
      const body = { question: q.id, code, language, ...(custom ? { stdin } : {}) };
      setOut(await interviewApi.runCode(attemptId, round, body));
    } catch (e) {
      setErr(parseError(e).message || "Could not run the code.");
    } finally {
      setBusy(false);
    }
  }
  const t = (e) => {
    if (e.key === "Tab") {
      e.preventDefault();
      const el = e.target;
      const s = el.selectionStart;
      setCode(`${code.slice(0, s)}    ${code.slice(el.selectionEnd)}`);
      requestAnimationFrame(() => { el.selectionStart = el.selectionEnd = s + 4; });
    }
  };
  return (
    <div className="space-y-3">
      <p className="text-xs text-slate-500">Language: {language}. Code runs in an isolated sandbox, never on the web server.</p>
      <textarea aria-label="Code editor" value={code} onChange={(e) => setCode(e.target.value)} onKeyDown={t} spellCheck={false}
        className="h-64 w-full rounded-lg border border-slate-300 bg-slate-900 p-3 font-mono text-sm text-slate-100 outline-none focus:ring-2 focus:ring-indigo-300" />
      {q.sample_tests.length > 0 && (
        <details className="text-sm"><summary className="cursor-pointer text-slate-600">Sample tests ({q.sample_tests.length})</summary>
          <ul className="mt-2 space-y-1 font-mono text-xs">{q.sample_tests.map((s, i) => <li key={i}>input: {JSON.stringify(s.input)} {"->"} expected: {JSON.stringify(s.expected)}</li>)}</ul></details>
      )}
      <div className="flex flex-wrap gap-2">
        <Button variant="secondary" loading={busy} onClick={() => run(false)}>Run sample tests</Button>
        <input aria-label="Custom input" value={stdin} onChange={(e) => setStdin(e.target.value)} placeholder="Custom stdin" className="rounded-lg border border-slate-300 px-3 py-2 text-sm" />
        <Button variant="secondary" loading={busy} onClick={() => run(true)}>Run with input</Button>
      </div>
      <Alert>{err}</Alert>
      {out?.tests && (
        <ul className="space-y-1 text-sm">
          {out.tests.map((r, i) => (
            <li key={i} className="flex items-center gap-2"><Badge tone={r.passed ? "green" : "red"}>{r.passed ? "pass" : "fail"}</Badge>
              <span className="font-mono text-xs">{r.hidden ? "hidden test" : `got ${JSON.stringify(r.actual ?? r.stdout ?? "")}`} {r.error && ` - ${r.error}`}</span></li>
          ))}
        </ul>
      )}
      {out?.custom && <pre className="max-h-40 overflow-auto rounded bg-slate-100 p-2 text-xs">{out.custom.stdout}{out.custom.stderr && `\n${out.custom.stderr}`}{out.custom.timed_out && "\n(timed out)"}</pre>}
    </div>
  );
}

function Result({ round, attemptId }) {
  const r = round.result;
  return (
    <Card title={`Round ${round.round_number}: ${round.title} - ${round.state === "PASSED" ? "passed" : "not passed"}`}>
      <p className="text-3xl font-semibold">{fmtScore(round.score)} <span className="text-sm font-normal text-slate-500">pass mark {round.passing_score}%</span></p>
      {round.ended_early && <p className="mt-1 text-sm text-amber-700">You ended this round early, so unanswered questions scored zero.</p>}
      {r && (
        <div className="mt-3 space-y-3 text-sm">
          <p>{r.summary}</p>
          {r.evaluator && <p className="text-xs text-slate-500">Evaluator: {r.evaluator}</p>}
          {r.strengths?.length > 0 && <div><p className="font-medium">Strengths</p><ul className="list-disc pl-5">{r.strengths.map((s) => <li key={s}>{s}</li>)}</ul></div>}
          {r.weaknesses?.length > 0 && <div><p className="font-medium">To improve</p><ul className="list-disc pl-5">{r.weaknesses.map((s) => <li key={s}>{s}</li>)}</ul></div>}
          {r.recommended_topics?.length > 0 && <div><p className="font-medium">Revise</p><p>{r.recommended_topics.join(", ")}</p></div>}
        </div>
      )}
      <div className="mt-4 flex gap-3">
        <Link to={`/candidate/interviews/${attemptId}`}><Button>Back to rounds</Button></Link>
        <Link to={`/candidate/interviews/${attemptId}/report`}><Button variant="secondary">Detailed report</Button></Link>
      </div>
    </Card>
  );
}

export default function InterviewRoomPage() {
  const { id, n } = useParams();
  const caps = useLoad(() => interviewApi.capabilities());
  const [round, setRound] = useState(null);
  const [loadError, setLoadError] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [text, setText] = useState("");
  const [option, setOption] = useState("");
  const [code, setCode] = useState("");
  const [mode, setMode] = useState("TEXT");
  const [source, setSource] = useState(undefined);
  const [live, setLive] = useState(false);
  const speech = useSpeech();
  const recorder = useRef(null);
  const [recording, setRecording] = useState(false);

  const load = useCallback(async () => {
    try {
      const r = await interviewApi.round(id, n);
      setRound(r);
      setLoadError("");
    } catch (err) {
      setLoadError(parseError(err).message || "Could not load this round.");
    }
  }, [id, n]);
  useEffect(() => { load(); }, [load]);

  // Live events (AI messages and round results). The REST API stays the source of truth, so a missed event is harmless.
  useEffect(() => {
    let socket;
    let closed = false;
    openSocket({ scope: "attempt", id, path: `/ws/interviews/${id}/`, onMessage: () => load(), onClose: () => !closed && setLive(false) })
      .then((s) => { socket = s; setLive(true); })
      .catch(() => setLive(false));
    return () => { closed = true; socket?.close(); };
  }, [id, load]);

  const q = round?.current_question;
  useEffect(() => {
    setText(""); setOption(""); setMode("TEXT"); setSource(undefined); setCode(q?.starter_code ?? "");
    speech.silence();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [q?.id]);

  async function submit(skipped = false) {
    setBusy(true);
    setError("");
    speech.stop();
    try {
      const body = { question: q.id, skipped, input_mode: mode };
      if (!skipped) {
        if (q.question_type === "MCQ") body.selected_option = option;
        else if (q.question_type === "CODING") { body.code = code; body.language = q.language; }
        else { body.answer_text = text; if (mode === "VOICE" && source) body.transcript_source = source; }
      }
      setRound(await interviewApi.answer(id, n, body));
    } catch (err) {
      const p = parseError(err);
      setError(p.message || Object.values(p.fields).join(" "));
      if (p.code === "not_current_question" || p.code === "round_closed") load();
    } finally {
      setBusy(false);
    }
  }

  async function finishEarly() {
    if (!window.confirm("End this round now? Unanswered questions score zero.")) return;
    try { setRound(await interviewApi.finish(id, n)); } catch (err) { setError(parseError(err).message); }
  }

  function toggleBrowserVoice() {
    if (speech.listening) return speech.stop();
    setMode("VOICE");
    setSource("BROWSER_STT");
    speech.listen(setText);
  }

  async function toggleServerRecording() {
    if (recording) { recorder.current?.stop(); return; }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const chunks = [];
      const rec = new MediaRecorder(stream);
      rec.ondataavailable = (e) => chunks.push(e.data);
      rec.onstop = async () => {
        stream.getTracks().forEach((t) => t.stop());
        setRecording(false);
        try {
          const r = await interviewApi.transcribe(id, n, new Blob(chunks, { type: rec.mimeType || "audio/webm" }));
          setText(r.text); setMode("VOICE"); setSource("PROVIDER_STT");
        } catch (err) { setError(parseError(err).message || "Transcription failed."); }
      };
      recorder.current = rec;
      rec.start();
      setRecording(true);
    } catch {
      setError("Microphone permission was denied.");
    }
  }

  if (loadError) return <Alert>{loadError}</Alert>;
  if (!round) return <Spinner />;
  if (round.state !== "IN_PROGRESS") return <Result round={round} attemptId={id} />;

  const canSubmit = q && (q.question_type === "MCQ" ? !!option : q.question_type === "CODING" ? code.trim() : text.trim());
  const serverStt = caps.data?.speech_to_text.server_transcription && !speech.supported.recognition;
  return (
    <div className="mx-auto max-w-3xl">
      <CapabilityBanner caps={caps.data} />
      <div className="mb-3 flex items-center justify-between">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">Round {round.round_number}: {round.title}</h1>
          <p className="text-xs text-slate-500">Try {round.try_number} - pass mark {round.passing_score}% {live ? "- live" : ""}</p>
        </div>
        <Timer seconds={q?.seconds_remaining} resetKey={q?.id} onExpire={load} />
      </div>
      <ProgressBar value={(round.answered / Math.max(1, round.total_questions)) * 100} />
      <p className="mb-3 mt-1 text-xs text-slate-500">Question {round.answered + 1} of {round.total_questions}</p>
      <Alert>{error}</Alert>
      {q ? (
        <Card>
          <div className="mb-3 flex items-start justify-between gap-3">
            <div>
              <div className="mb-1 flex gap-2"><Badge tone="indigo">{q.question_type.toLowerCase()}</Badge><Badge>{q.difficulty.toLowerCase()}</Badge>{q.is_follow_up && <Badge tone="amber">follow-up</Badge>}</div>
              <p className="whitespace-pre-line text-base text-slate-900">{q.text}</p>
            </div>
            {speech.supported.synthesis && (
              <button onClick={() => speech.speak(q.text)} className="rounded-lg p-2 text-slate-600 hover:bg-slate-100" aria-label="Read question aloud"><Volume2 size={18} /></button>
            )}
          </div>
          {q.question_type === "MCQ" && (
            <fieldset className="space-y-2">
              <legend className="sr-only">Options</legend>
              {q.options.map((o) => (
                <label key={o.id} className={`flex cursor-pointer items-start gap-2 rounded-lg border p-3 text-sm ${option === o.id ? "border-indigo-500 bg-indigo-50" : "border-slate-200"}`}>
                  <input type="radio" name="opt" value={o.id} checked={option === o.id} onChange={() => setOption(o.id)} className="mt-0.5" />
                  <span><b className="uppercase">{o.id}.</b> {o.text}</span>
                </label>
              ))}
            </fieldset>
          )}
          {q.question_type === "CODING" && <CodePanel q={q} attemptId={id} round={n} code={code} setCode={setCode} language={q.language} />}
          {!["MCQ", "CODING"].includes(q.question_type) && (
            <div className="space-y-2">
              <TextArea aria-label="Your answer" rows={7} value={text} maxLength={10000}
                onChange={(e) => setText(e.target.value)} placeholder="Type your answer, or use voice and review the transcript before submitting." />
              <div className="flex flex-wrap items-center gap-2">
                {speech.supported.recognition && (
                  <Button variant="secondary" onClick={toggleBrowserVoice}>
                    {speech.listening ? <><Square size={14} /> Stop</> : <><Mic size={14} /> Answer by voice</>}
                  </Button>
                )}
                {serverStt && <Button variant="secondary" onClick={toggleServerRecording}>{recording ? <><Square size={14} /> Stop and transcribe</> : <><Mic size={14} /> Record answer</>}</Button>}
                {!speech.supported.recognition && !serverStt && <span className="text-xs text-slate-500">Voice input is not available in this browser. Type your answer.</span>}
                {speech.error && <span className="text-xs text-red-600">{speech.error}</span>}
              </div>
            </div>
          )}
          <div className="mt-4 flex flex-wrap items-center justify-between gap-2">
            <div className="flex gap-2">
              <Button loading={busy} disabled={!canSubmit} onClick={() => submit(false)}>Submit answer</Button>
              <Button variant="secondary" disabled={busy} onClick={() => submit(true)}>Skip</Button>
            </div>
            <button onClick={finishEarly} className="text-sm text-red-600">End round</button>
          </div>
        </Card>
      ) : <Spinner label="Preparing the next question..." />}
    </div>
  );
}
