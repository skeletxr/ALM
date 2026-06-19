import { useState } from "react";

const GROUP_NAME = { speech: "Voice", music: "Music", sound: "Sound" };

export default function TimelinePanel({ segments, timelineInit, duration }) {
  const [hover, setHover] = useState(null);
  if (!timelineInit && segments.length === 0) return null;

  const count = timelineInit?.count || segments.length;
  const segLen = timelineInit?.segment_length || 2;
  const total = duration || count * segLen;

  // Build slots: filled where a segment has arrived, pending otherwise.
  const slots = Array.from({ length: count }, (_, i) => {
    const seg = segments.find((s) => s.index === i);
    const start = i * segLen;
    const end = Math.min((i + 1) * segLen, total);
    return { i, seg, start, end };
  });

  return (
    <div className="timeline">
      <div className="timeline-track">
        {slots.map(({ i, seg, start, end }) => {
          const width = ((end - start) / total) * 100;
          const filled = Boolean(seg);
          const opacity = filled ? 0.35 + seg.score * 0.65 : 1;
          return (
            <div
              key={i}
              className={`tl-block ${filled ? `is-${seg.group}` : "is-pending"}`}
              style={{ width: `${width}%`, "--op": opacity }}
              onMouseEnter={() => filled && setHover(i)}
              onMouseLeave={() => setHover(null)}
            >
              {hover === i && filled && (
                <div className="tl-tip mono">
                  <div className="tl-tip-time">
                    {seg.start.toFixed(1)}s – {seg.end.toFixed(1)}s
                  </div>
                  <div className="tl-tip-label">
                    <span className="dot" /> {seg.label}
                  </div>
                  <div className="muted">
                    {GROUP_NAME[seg.group]} · {(seg.score * 100).toFixed(1)}%
                  </div>
                </div>
              )}
            </div>
          );
        })}
      </div>

      <div className="timeline-ruler mono muted">
        <span>0s</span>
        <span>{(total / 2).toFixed(1)}s</span>
        <span>{total.toFixed(1)}s</span>
      </div>

      <div className="timeline-progress mono muted">
        {segments.length} / {count} windows analysed
      </div>
    </div>
  );
}
