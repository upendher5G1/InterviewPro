import { Info } from "lucide-react";

// Shows exactly what this deployment can do. Never implies a feature that is not wired up.
export default function CapabilityBanner({ caps }) {
  if (!caps) return null;
  const notes = [];
  if (!caps.ai.is_real_ai) notes.push("Answers are scored by an offline keyword heuristic, not AI. Connect an AI provider for real evaluation.");
  if (!caps.avatar.integrated) notes.push("The AI interviewer avatar is not integrated in this deployment. Questions are shown as text and can be read aloud by your browser.");
  if (!caps.code_execution.enabled) notes.push("Code execution is turned off, so coding questions are not included.");
  if (caps.speech_to_text.browser_recognition) notes.push("Voice answers use your browser's speech recognition (best in Chrome or Edge). Review the transcript before submitting.");
  if (notes.length === 0) return null;
  return (
    <div role="note" className="mb-4 flex gap-2 rounded-xl border border-sky-200 bg-sky-50 p-3 text-sm text-sky-900">
      <Info size={18} className="mt-0.5 shrink-0" aria-hidden="true" />
      <ul className="space-y-1">{notes.map((n) => <li key={n}>{n}</li>)}</ul>
    </div>
  );
}
