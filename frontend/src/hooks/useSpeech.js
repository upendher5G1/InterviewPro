import { useCallback, useEffect, useRef, useState } from "react";

const Recognition = typeof window !== "undefined" ? window.SpeechRecognition || window.webkitSpeechRecognition : null;

// Browser speech: recognition (voice -> text) and synthesis (read the question aloud). Both are the browser's own
// features, so quality varies and nothing is sent to our servers. The transcript is always shown for review.
export function useSpeech() {
  const [listening, setListening] = useState(false);
  const [error, setError] = useState("");
  const recRef = useRef(null);
  const supported = { recognition: !!Recognition, synthesis: typeof window !== "undefined" && "speechSynthesis" in window };

  const stop = useCallback(() => {
    recRef.current?.stop();
    setListening(false);
  }, []);

  const listen = useCallback((onText) => {
    if (!Recognition) return;
    setError("");
    const rec = new Recognition();
    rec.lang = "en-IN";
    rec.interimResults = true;
    rec.continuous = true;
    let finalText = "";
    rec.onresult = (event) => {
      let interim = "";
      for (let i = event.resultIndex; i < event.results.length; i++) {
        const r = event.results[i];
        if (r.isFinal) finalText += `${r[0].transcript} `;
        else interim += r[0].transcript;
      }
      onText((finalText + interim).trim());
    };
    rec.onerror = (e) => {
      setError(e.error === "not-allowed" ? "Microphone permission was denied." : `Speech recognition error: ${e.error}`);
      setListening(false);
    };
    rec.onend = () => setListening(false);
    recRef.current = rec;
    rec.start();
    setListening(true);
  }, []);

  const speak = useCallback((text) => {
    if (!supported.synthesis) return;
    window.speechSynthesis.cancel();
    window.speechSynthesis.speak(new SpeechSynthesisUtterance(text));
  }, [supported.synthesis]);

  const silence = useCallback(() => supported.synthesis && window.speechSynthesis.cancel(), [supported.synthesis]);

  useEffect(() => () => { recRef.current?.abort?.(); silence(); }, [silence]);
  return { supported, listening, listen, stop, speak, silence, error };
}
