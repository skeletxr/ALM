import { useEffect, useState } from "react";

const ENGINE_LABEL = {
  elevenlabs: "ElevenLabs · scribe_v1",
  google: "Google Web Speech",
};

export default function TranscriptionPanel({ transcription }) {
  const [shown, setShown] = useState("");
  const [copied, setCopied] = useState(false);
  const text = transcription?.text || "";

  // Typewriter reveal.
  useEffect(() => {
    if (!text) {
      setShown("");
      return;
    }
    let i = 0;
    const step = Math.max(1, Math.floor(text.length / 220));
    const id = setInterval(() => {
      i += step;
      setShown(text.slice(0, i));
      if (i >= text.length) clearInterval(id);
    }, 16);
    return () => clearInterval(id);
  }, [text]);

  if (!transcription) return null;

  const words = text.trim() ? text.trim().split(/\s+/).length : 0;

  return (
    <div className="transcript card is-speech">
      <div className="transcript-head">
        <span className="transcript-badge mono">
          <span className="dot" />
          {transcription.engine
            ? ENGINE_LABEL[transcription.engine] || transcription.engine
            : "no speech engine"}
        </span>
        {text && (
          <button
            onClick={() => {
              navigator.clipboard?.writeText(text);
              setCopied(true);
              setTimeout(() => setCopied(false), 1400);
            }}
          >
            {copied ? "copied ✓" : "copy"}
          </button>
        )}
      </div>

      {text ? (
        <>
          <p className="transcript-text">
            “{shown}
            {shown.length < text.length && <span className="caret">▏</span>}”
          </p>
          <p className="muted mono transcript-foot">{words} words spoken</p>
        </>
      ) : (
        <p className="muted transcript-empty">
          {transcription.error === "no_key"
            ? "No ElevenLabs key set — and no speech was recognised in this audio."
            : transcription.error || "No speech detected in this audio."}
        </p>
      )}
    </div>
  );
}
