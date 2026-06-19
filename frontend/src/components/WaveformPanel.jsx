import { useEffect, useRef } from "react";

const GROUP_COLOR = {
  speech: "#3e4a59",
  music: "#8a9a7b",
  sound: "#b07156",
};

/**
 * Canvas waveform drawn from downsampled peaks. Segment results, as they
 * stream in, tint the bars beneath them by speech/music/sound group.
 */
export default function WaveformPanel({ waveform, segments, duration }) {
  const canvasRef = useRef(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas || !waveform?.peaks?.length) return;

    const dpr = window.devicePixelRatio || 1;
    const w = canvas.clientWidth;
    const h = canvas.clientHeight;
    canvas.width = w * dpr;
    canvas.height = h * dpr;
    const ctx = canvas.getContext("2d");
    ctx.scale(dpr, dpr);
    ctx.clearRect(0, 0, w, h);

    const peaks = waveform.peaks;
    const dur = duration || waveform.duration || 1;
    const mid = h / 2;
    const barW = w / peaks.length;

    // Map each peak's time to a segment group color (default ink-faint).
    const colorAt = (t) => {
      const seg = segments.find((s) => t >= s.start && t < s.end);
      return seg ? GROUP_COLOR[seg.group] || "#9a958b" : "#cbc4b6";
    };

    peaks.forEach((p, i) => {
      const t = (i / peaks.length) * dur;
      const barH = Math.max(1.5, p * (h * 0.46));
      ctx.fillStyle = colorAt(t);
      ctx.fillRect(i * barW, mid - barH, Math.max(0.7, barW - 0.6), barH * 2);
    });

    // center hairline
    ctx.strokeStyle = "rgba(43,42,40,0.12)";
    ctx.beginPath();
    ctx.moveTo(0, mid);
    ctx.lineTo(w, mid);
    ctx.stroke();
  }, [waveform, segments, duration]);

  if (!waveform) return null;

  return (
    <div className="waveform card">
      <canvas ref={canvasRef} className="waveform-canvas" />
      <div className="waveform-axis mono muted">
        <span>0.00s</span>
        <span>{(duration || waveform.duration || 0).toFixed(2)}s</span>
      </div>
    </div>
  );
}
