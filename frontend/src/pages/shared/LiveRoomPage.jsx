import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { Camera, CameraOff, Mic, MicOff, PhoneOff } from "lucide-react";
import { sessionApi } from "../../api/endpoints";
import { openWithTicket } from "../../api/ws";
import { Alert, Badge, Button, Card, Spinner, TextArea } from "../../components/ui";
import { useAuth } from "../../context/AuthContext";
import { parseError } from "../../utils/errors";

// WebRTC video room. The server only relays small signaling messages; media flows browser to browser (through the
// TURN relay when a direct path is not possible). Recording is client-side and uploaded only with consent from both.
export default function LiveRoomPage() {
  const { id } = useParams();
  const { user } = useAuth();
  const navigate = useNavigate();
  const recruiter = user.role === "RECRUITER";
  const [phase, setPhase] = useState("joining");
  const [error, setError] = useState("");
  const [peerPresent, setPeerPresent] = useState(false);
  const [connState, setConnState] = useState("new");
  const [messages, setMessages] = useState([]);
  const [chat, setChat] = useState("");
  const [media, setMedia] = useState({ camera: true, mic: true });
  const [recording, setRecording] = useState({ consent: { recruiter: false, candidate: false }, allowed: false, retention_days: 0 });
  const [recState, setRecState] = useState("idle");
  const [notes, setNotes] = useState([]);
  const [noteText, setNoteText] = useState("");
  const [feedback, setFeedback] = useState({ rating: 3, recommendation: "MAYBE", strengths: "", weaknesses: "", comments: "" });
  const [ended, setEnded] = useState(false);

  const localVideo = useRef(null);
  const remoteVideo = useRef(null);
  const pc = useRef(null);
  const ws = useRef(null);
  const stream = useRef(null);
  const iceServers = useRef([]);
  const pendingIce = useRef([]);
  const recorder = useRef(null);
  const recChunks = useRef([]);
  const recStart = useRef(0);
  const makingOffer = useRef(false);

  const send = (obj) => ws.current?.readyState === 1 && ws.current.send(JSON.stringify(obj));

  const buildPeer = useCallback(() => {
    pc.current?.close();
    const peer = new RTCPeerConnection({ iceServers: iceServers.current });
    stream.current?.getTracks().forEach((t) => peer.addTrack(t, stream.current));
    peer.ontrack = (e) => { if (remoteVideo.current) remoteVideo.current.srcObject = e.streams[0]; };
    peer.onicecandidate = (e) => e.candidate && send({ type: "signal", kind: "ice", data: e.candidate.toJSON() });
    peer.onconnectionstatechange = () => setConnState(peer.connectionState);
    pc.current = peer;
    pendingIce.current = [];
    return peer;
  }, []);

  // The recruiter is the "caller": they create the offer when the candidate is present.
  const makeOffer = useCallback(async () => {
    const peer = pc.current ?? buildPeer();
    if (makingOffer.current) return;
    makingOffer.current = true;
    try {
      const offer = await peer.createOffer();
      await peer.setLocalDescription(offer);
      send({ type: "signal", kind: "offer", data: { type: offer.type, sdp: offer.sdp } });
    } finally { makingOffer.current = false; }
  }, [buildPeer]);

  const onSignal = useCallback(async (msg) => {
    const peer = pc.current ?? buildPeer();
    try {
      if (msg.kind === "offer") {
        await peer.setRemoteDescription(msg.data);
        const answer = await peer.createAnswer();
        await peer.setLocalDescription(answer);
        send({ type: "signal", kind: "answer", data: { type: answer.type, sdp: answer.sdp } });
        pendingIce.current.splice(0).forEach((c) => peer.addIceCandidate(c).catch(() => {}));
      } else if (msg.kind === "answer") {
        await peer.setRemoteDescription(msg.data);
        pendingIce.current.splice(0).forEach((c) => peer.addIceCandidate(c).catch(() => {}));
      } else if (msg.kind === "ice") {
        if (peer.remoteDescription) await peer.addIceCandidate(msg.data).catch(() => {});
        else pendingIce.current.push(msg.data);
      }
    } catch { /* a stale or duplicate signal; the connection state shows if it matters */ }
  }, [buildPeer]);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const joined = await sessionApi.join(id);
        iceServers.current = joined.ice_servers;
        setRecording(joined.recording);
        try {
          stream.current = await navigator.mediaDevices.getUserMedia({ video: true, audio: true });
        } catch {
          setError("Camera or microphone is blocked. You can still chat, but others will not see or hear you.");
        }
        if (cancelled) return;
        if (localVideo.current && stream.current) localVideo.current.srcObject = stream.current;
        buildPeer();
        ws.current = await openWithTicket({
          path: `/ws/sessions/${id}/`, ticket: joined.ws_ticket,
          onMessage: (m) => {
            if (m.type === "peer.join" || m.type === "peer.hello") { setPeerPresent(true); if (recruiter && m.type === "peer.join") makeOffer(); if (recruiter && m.type === "peer.hello") makeOffer(); }
            else if (m.type === "peer.left") { setPeerPresent(false); setConnState("new"); if (remoteVideo.current) remoteVideo.current.srcObject = null; buildPeer(); }
            else if (m.type === "signal") onSignal(m);
            else if (m.type === "chat") setMessages((x) => [...x, m]);
            else if (m.type === "session.ended") { setEnded(true); }
            else if (m.type === "recording.consent") setRecording(m.recording);
          },
          onClose: (e) => { if (!cancelled) setError(e.code === 4429 ? "Disconnected for sending too many messages." : "Connection to the room closed."); },
        });
        sessionApi.messages(id).then((rows) => setMessages(rows.map((r) => ({ ...r, role: r.sender })))).catch(() => {});
        if (recruiter) sessionApi.notes(id).then(setNotes).catch(() => {});
        setPhase("in");
      } catch (err) {
        setError(parseError(err).message || "Could not join this room.");
        setPhase("failed");
      }
    })();
    return () => {
      cancelled = true;
      ws.current?.close();
      pc.current?.close();
      stream.current?.getTracks().forEach((t) => t.stop());
      if (recorder.current?.state === "recording") recorder.current.stop();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);

  // Poll recording consent so both sides see the other's decision (and a withdrawal) quickly.
  useEffect(() => {
    if (phase !== "in") return undefined;
    const t = setInterval(() => sessionApi.recordings(id).then(() => {}).catch(() => {}), 60000);
    const c = setInterval(async () => {
      try { const s = await sessionApi.get(id); if (s.recording) setRecording(s.recording); } catch { /* ignore */ }
    }, 5000);
    return () => { clearInterval(t); clearInterval(c); };
  }, [phase, id]);

  const myKey = recruiter ? "recruiter" : "candidate";
  async function setConsent(granted) {
    try {
      const r = await sessionApi.consent(id, granted);
      setRecording(r);
      if (!granted && recorder.current?.state === "recording") stopRecording(false);
    } catch (e) { setError(parseError(e).message); }
  }

  function startRecording() {
    if (!recording.allowed) return setError("Recording needs consent from both participants.");
    const tracks = [...(stream.current?.getTracks() ?? [])];
    const remote = remoteVideo.current?.srcObject;
    remote?.getAudioTracks().forEach((t) => tracks.push(t));
    if (!tracks.length) return setError("Nothing to record yet.");
    recChunks.current = [];
    const rec = new MediaRecorder(new MediaStream(tracks), { mimeType: MediaRecorder.isTypeSupported("video/webm") ? "video/webm" : undefined });
    rec.ondataavailable = (e) => e.data.size && recChunks.current.push(e.data);
    rec.onstop = async () => {
      if (recorder.current?.discard) return;
      setRecState("uploading");
      try {
        await sessionApi.uploadRecording(id, new Blob(recChunks.current, { type: "video/webm" }), Math.round((Date.now() - recStart.current) / 1000));
        setRecState("saved");
      } catch (e) { setRecState("idle"); setError(parseError(e).message || "Recording upload failed."); }
    };
    recStart.current = Date.now();
    rec.start(5000);
    recorder.current = rec;
    setRecState("recording");
  }
  function stopRecording(upload = true) {
    if (!recorder.current) return;
    recorder.current.discard = !upload;
    recorder.current.stop();
    if (!upload) setRecState("idle");
  }

  function toggle(kind) {
    const next = { ...media, [kind]: !media[kind] };
    stream.current?.getTracks().filter((t) => t.kind === (kind === "mic" ? "audio" : "video")).forEach((t) => { t.enabled = next[kind]; });
    setMedia(next);
    send({ type: "media", state: next });
  }
  function sendChat(e) {
    e.preventDefault();
    if (!chat.trim()) return;
    send({ type: "chat", text: chat.trim() });
    setChat("");
  }
  async function leave() { navigate(recruiter ? "/recruiter/sessions" : "/candidate/sessions"); }
  async function endSession() {
    if (!window.confirm("End the interview for everyone?")) return;
    try { await sessionApi.end(id); setEnded(true); } catch (e) { setError(parseError(e).message); }
  }
  async function addNote(e) {
    e.preventDefault();
    if (!noteText.trim()) return;
    try { const n = await sessionApi.addNote(id, noteText.trim()); setNotes((x) => [...x, n]); setNoteText(""); } catch (err) { setError(parseError(err).message); }
  }
  async function saveFeedback(e) {
    e.preventDefault();
    try {
      await sessionApi.saveFeedback(id, {
        ...feedback, rating: Number(feedback.rating),
        strengths: feedback.strengths, weaknesses: feedback.weaknesses, comments: feedback.comments,
      });
      setError("");
      window.alert("Feedback saved.");
    } catch (err) { const p = parseError(err); setError(p.message || Object.values(p.fields).join(" ")); }
  }

  if (phase === "joining") return <Spinner label="Joining the room..." />;
  if (phase === "failed") return <div className="space-y-3"><Alert>{error}</Alert><Link className="text-indigo-600" to={recruiter ? "/recruiter/sessions" : "/candidate/sessions"}>Back</Link></div>;

  return (
    <div className="grid gap-4 lg:grid-cols-[1fr_320px]">
      <div className="space-y-3">
        <Alert>{error}</Alert>
        {ended && <Alert kind="info">The interview has ended. You can leave this page.</Alert>}
        <div className="relative overflow-hidden rounded-2xl bg-slate-900">
          <video ref={remoteVideo} autoPlay playsInline className="aspect-video w-full object-cover" aria-label="Other participant" />
          {!peerPresent && <p className="absolute inset-0 flex items-center justify-center text-sm text-slate-300">Waiting for the other participant to join...</p>}
          <video ref={localVideo} autoPlay playsInline muted className="absolute bottom-3 right-3 w-36 rounded-lg border border-white/30 bg-slate-800" aria-label="You" />
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Button variant="secondary" onClick={() => toggle("mic")} aria-label={media.mic ? "Mute microphone" : "Unmute microphone"}>{media.mic ? <Mic size={16} /> : <MicOff size={16} />}</Button>
          <Button variant="secondary" onClick={() => toggle("camera")} aria-label={media.camera ? "Turn camera off" : "Turn camera on"}>{media.camera ? <Camera size={16} /> : <CameraOff size={16} />}</Button>
          <Button variant="secondary" onClick={leave}><PhoneOff size={16} /> Leave</Button>
          {recruiter && <Button onClick={endSession}>End interview</Button>}
          <Badge tone={connState === "connected" ? "green" : "amber"}>{connState === "connected" ? "connected" : peerPresent ? "connecting" : "waiting"}</Badge>
        </div>

        <Card title="Recording">
          <p className="text-sm text-slate-600">Recording is off unless both of you agree. Your choice can be withdrawn at any time. Recordings are kept for {recording.retention_days} days, then deleted, and are visible only to the two participants.</p>
          <p className="mt-2 text-sm">Recruiter: <b>{recording.consent.recruiter ? "agreed" : "not agreed"}</b> - Candidate: <b>{recording.consent.candidate ? "agreed" : "not agreed"}</b></p>
          <div className="mt-2 flex flex-wrap gap-2">
            {!recording.consent[myKey] ? <Button variant="secondary" onClick={() => setConsent(true)}>I consent to recording</Button> : <Button variant="secondary" onClick={() => setConsent(false)}>Withdraw consent</Button>}
            {recording.allowed && recState !== "recording" && recState !== "uploading" && <Button onClick={startRecording}>Start recording on my device</Button>}
            {recState === "recording" && <Button onClick={() => stopRecording(true)}>Stop and upload</Button>}
            {recState === "uploading" && <span className="text-sm text-slate-500">Uploading...</span>}
            {recState === "saved" && <span className="text-sm text-emerald-700">Recording saved.</span>}
          </div>
          <p className="mt-2 text-xs text-slate-500">The server refuses uploads without both consents, but it cannot stop a browser or device from recording locally. Please respect the other person's choice.</p>
        </Card>

        {recruiter && (
          <>
            <Card title="Private notes (only you can see these)">
              <ul className="mb-2 space-y-1 text-sm">{notes.map((n) => <li key={n.id} className="rounded bg-slate-50 p-2">{n.text}</li>)}</ul>
              <form onSubmit={addNote} className="flex gap-2"><input aria-label="New note" value={noteText} onChange={(e) => setNoteText(e.target.value)} className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm" /><Button type="submit">Add</Button></form>
            </Card>
            <Card title="Feedback (content-based; do not use appearance, accent or personality guesses)">
              <form onSubmit={saveFeedback} className="space-y-2">
                <div className="grid gap-2 sm:grid-cols-2">
                  <label className="text-sm">Rating (1-5)<input type="number" min="1" max="5" value={feedback.rating} onChange={(e) => setFeedback({ ...feedback, rating: e.target.value })} className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2" /></label>
                  <label className="text-sm">Recommendation
                    <select value={feedback.recommendation} onChange={(e) => setFeedback({ ...feedback, recommendation: e.target.value })} className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2">
                      {["STRONG_HIRE", "HIRE", "MAYBE", "NO_HIRE"].map((v) => <option key={v}>{v}</option>)}
                    </select></label>
                </div>
                <TextArea label="Strengths" rows={2} value={feedback.strengths} onChange={(e) => setFeedback({ ...feedback, strengths: e.target.value })} />
                <TextArea label="Weaknesses" rows={2} value={feedback.weaknesses} onChange={(e) => setFeedback({ ...feedback, weaknesses: e.target.value })} />
                <TextArea label="Comments" rows={2} value={feedback.comments} onChange={(e) => setFeedback({ ...feedback, comments: e.target.value })} />
                <Button type="submit">Save feedback</Button>
              </form>
            </Card>
          </>
        )}
      </div>

      <Card title="Chat" className="flex h-[32rem] flex-col">
        <ul className="flex-1 space-y-2 overflow-auto text-sm" aria-live="polite">
          {messages.map((m, i) => (
            <li key={m.id ?? i} className={m.role === (recruiter ? "RECRUITER" : "CANDIDATE") ? "text-right" : ""}>
              <span className={`inline-block max-w-[85%] rounded-lg px-3 py-1.5 ${m.role === (recruiter ? "RECRUITER" : "CANDIDATE") ? "bg-indigo-600 text-white" : "bg-slate-100 text-slate-900"}`}>{m.text}</span>
            </li>
          ))}
        </ul>
        <form onSubmit={sendChat} className="mt-2 flex gap-2">
          <input aria-label="Chat message" value={chat} maxLength={2000} onChange={(e) => setChat(e.target.value)} className="min-w-0 flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm" />
          <Button type="submit">Send</Button>
        </form>
      </Card>
    </div>
  );
}
