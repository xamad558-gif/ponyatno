import { useEffect, useState } from "react";
import { useSession } from "../shared/session";
import "./strings";

// Sound for a Russian word or sentence. A recording is played when the lesson
// has one; until recordings exist the browser's own Russian voice reads the
// text (Web Speech API). Stress marks are removed first: speech engines read
// the combining accent as noise.

export interface Audio { url: string }

const plain = (text: string) => text.normalize("NFD").replace(/́/g, "").normalize("NFC");

export function russianVoice(): SpeechSynthesisVoice | null {
  if (typeof window === "undefined" || !("speechSynthesis" in window)) return null;
  const voices = window.speechSynthesis.getVoices();
  return voices.find((v) => v.lang === "ru-RU") ?? voices.find((v) => v.lang.toLowerCase().startsWith("ru")) ?? null;
}

// Voices load asynchronously in Chrome; re-render once they arrive.
export function useVoice(): SpeechSynthesisVoice | null {
  const [voice, setVoice] = useState(russianVoice);
  useEffect(() => {
    if (!("speechSynthesis" in window)) return;
    const update = () => setVoice(russianVoice());
    window.speechSynthesis.addEventListener("voiceschanged", update);
    update();
    return () => window.speechSynthesis.removeEventListener("voiceschanged", update);
  }, []);
  return voice;
}

export function speak(text: string, voice: SpeechSynthesisVoice | null, rate = 0.85) {
  const synth = window.speechSynthesis;
  synth.cancel();
  const u = new SpeechSynthesisUtterance(plain(text));
  u.lang = "ru-RU";
  if (voice) u.voice = voice;
  u.rate = rate;
  synth.speak(u);
}

export function Speak({ text, audio }: { text: string; audio?: Audio | null }) {
  const { t } = useSession();
  const voice = useVoice();
  const [slow, setSlow] = useState(false);
  if (!audio && !voice) return null;
  function play() {
    if (audio) { void new window.Audio(audio.url).play(); return; }
    speak(text, voice, slow ? 0.6 : 0.85);
    setSlow(!slow);          // every second press is slower
  }
  return (
    <button type="button" className="speak" onClick={play}
      aria-label={t("listen")} title={audio ? t("listen") : t("listen_tts")}>
      <span aria-hidden="true">🔊</span>
    </button>
  );
}

