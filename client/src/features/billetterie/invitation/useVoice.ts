import { useCallback, useEffect, useRef, useState } from "react";
import type { Voice } from "./types";

/**
 * Reads the invitation aloud: the recording when there is one, otherwise the voice of the phone. The phone only
 * reads French or English: the languages of Togo are recorded by real people.
 */
export function useVoice(voices: Voice[], text: string, locale: string) {
  const [language, setLanguage] = useState(() => voices.find((v) => v.language === locale)?.language ?? voices[0]?.language ?? locale);
  const [speaks, setSpeaks] = useState(false);
  const [playing, setPlaying] = useState(false);
  const audio = useRef<HTMLAudioElement | null>(null);
  const chosen = voices.find((v) => v.language === language);

  useEffect(() => {
    const synth = window.speechSynthesis;
    if (!synth) return;
    const look = () => setSpeaks(synth.getVoices().some((v) => v.lang.toLowerCase().startsWith(locale)));
    look();
    synth.addEventListener?.("voiceschanged", look);
    return () => synth.removeEventListener?.("voiceschanged", look);
  }, [locale]);

  const stop = useCallback(() => {
    audio.current?.pause();
    audio.current = null;
    window.speechSynthesis?.cancel();
    setPlaying(false);
  }, []);
  useEffect(() => stop, [stop]);

  const speak = useCallback((words: string) => {
    const said = new SpeechSynthesisUtterance(words);
    said.lang = locale === "en" ? "en-GB" : "fr-FR";
    said.rate = 0.9;
    said.onend = said.onerror = () => setPlaying(false);
    setPlaying(true);
    window.speechSynthesis.speak(said);
  }, [locale]);

  const play = (wanted = language) => {
    stop();
    setLanguage(wanted);
    const voice = voices.find((v) => v.language === wanted);
    if (!voice) return speak(text);
    const player = new Audio(voice.url);
    audio.current = player;
    player.onended = () => setPlaying(false);
    // A recording that cannot be read leaves the voice of the phone
    player.onerror = () => { if (audio.current === player) { if (speaks) speak(text); else setPlaying(false); } };
    setPlaying(true);
    player.play().catch(() => undefined);
  };
  return { available: voices.length > 0 || speaks, language: chosen?.language ?? locale, playing, play, stop };
}
