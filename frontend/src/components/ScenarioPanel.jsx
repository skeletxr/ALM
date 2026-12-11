import { useState } from "react";

const GROUP_NAME = { speech: "Voice", music: "Music", sound: "Sound" };

const fmt = (t) => {
  const m = Math.floor(t / 60);
  const s = Math.round(t % 60);
  return m ? `${m}:${String(s).padStart(2, "0")}` : `${s}s`;
};

function ConfidenceRing({ value, level }) {
  const r = 46;
  const c = 2 * Math.PI * r;
  return (
    <div className={`conf-ring is-${level}`}>
      <svg viewBox="0 0 110 110" width="110" height="110">
        <circle cx="55" cy="55" r={r} className="conf-ring-bg" />
        <circle
          cx="55"
          cy="55"
          r={r}
          className="conf-ring-fg"
          strokeDasharray={c}
          strokeDashoffset={c * (1 - value)}
          transform="rotate(-90 55 55)"
        />
      </svg>
      <div className="conf-ring-text">
        <span className="conf-ring-num">{Math.round(value * 100)}</span>
        <span className="conf-ring-unit mono">% {level}</span>
      </div>
    </div>
  );
}

function Facts({ facts }) {
  const rows = [
    ["場", "Setting", facts.setting],
    ["人", "People", facts.people],
    ["情", "Mood", facts.mood],
    ["力", "Energy", facts.energy],
    ["間", "Pace", facts.pace],
  ];
  return (
    <div className="scn-facts">
      {rows.map(([k, label, val]) => (
        <div key={label} className="scn-fact">
          <span className="scn-fact-kana">{k}</span>
          <span className="scn-fact-label mono">{label}</span>
          <span className="scn-fact-val">{val}</span>
        </div>
      ))}
    </div>
  );
}

function Mix({ mix }) {
  const parts = [
    ["speech", "Voice", mix.speech],
    ["music", "Music", mix.music],
    ["sound", "Sound", mix.sound],
  ];
  return (
    <div className="scn-mix">
      <div className="scn-mix-bar">
        {parts.map(([g, , v]) =>
          v > 0.001 ? (
            <div key={g} className={`is-${g}`} style={{ width: `${v * 100}%` }} />
          ) : null
        )}
      </div>
      <div className="scn-mix-legend mono">
        {parts.map(([g, name, v]) => (
          <span key={g} className={`is-${g}`}>
            <i className="dot" /> {name} {Math.round(v * 100)}%
          </span>
        ))}
      </div>
    </div>
  );
}

function Candidate({ cand, rank, max }) {
  const [open, setOpen] = useState(rank === 0);
  const pct = Math.max(2, (cand.confidence / max) * 100);
  return (
    <div className={`cand ${rank === 0 ? "is-top" : ""}`}>
      <button className="cand-head" onClick={() => setOpen((o) => !o)}>
        <span className="cand-kana">{cand.kana}</span>
        <span className="cand-name">{cand.name}</span>
        <span className="cand-pct mono">{(cand.confidence * 100).toFixed(0)}%</span>
        <span className="cand-caret mono">{open ? "−" : "+"}</span>
      </button>
      <div className="bar-track">
        <div className="bar-fill cand-fill" style={{ width: `${pct}%` }} />
      </div>
      {open && (
        <div className="cand-evidence">
          {cand.evidence.length ? (
            cand.evidence.map((e, i) => (
              <span key={i} className={`chip chip--${e.kind}`}>
                <span className="chip-kind mono">{e.kind === "sound" ? "♪" : "“”"}</span>
                {e.text}
              </span>
            ))
          ) : (
            <span className="muted mono">no direct evidence — structural hint only</span>
          )}
        </div>
      )}
    </div>
  );
}

function Storyline({ chapters, notable }) {
  if (!chapters.length) return null;
  return (
    <div className="story">
      {chapters.map((c, i) => (
        <div key={i} className={`story-step is-${c.group}`}>
          <div className="story-time mono">
            {fmt(c.start)} – {fmt(c.end)}
          </div>
          <div className="story-dot" />
          <div className="story-body">
            <div className="story-label">{c.label}</div>
            <div className="muted mono story-meta">
              {GROUP_NAME[c.group]} · {(c.confidence * 100).toFixed(0)}% sure
            </div>
          </div>
        </div>
      ))}
      {notable.length > 0 && (
        <div className="story-notable">
          <span className="mono muted">stand-out moments</span>
          {notable.map((n, i) => (
            <span key={i} className={`chip chip--${n.group}`}>
              <span className="chip-kind mono">{fmt(n.time)}</span>
              {n.label}
            </span>
          ))}
        </div>
      )}
    </div>
  );
}

export default function ScenarioPanel({ scenario, pending }) {
  if (!scenario) {
    return (
      <div className="scn-pending paper-card">
        {pending && <span className="caret" />}
        <p className="muted mono">
          {pending
            ? "the machine is weighing what it heard against what it knows of the world…"
            : "No prediction arrived from the server. The backend is probably running an older version — restart it (uvicorn app:app --port 8000) and analyse again."}
        </p>
      </div>
    );
  }
  if (scenario.error) {
    return <p className="muted mono">Prediction error: {scenario.error}</p>;
  }

  const top = scenario.candidates[0]?.confidence || 1;

  return (
    <div className="scn">
      <div className="scn-hero paper-card">
        <div className="scn-hero-main">
          <div className="scn-kana">{scenario.kana}</div>
          <div className="scn-eyebrow mono">most likely scenario</div>
          <h3 className="scn-headline">{scenario.headline}</h3>
          <p className="scn-desc">{scenario.description}</p>
        </div>
        <div className="scn-hero-side">
          <ConfidenceRing
            value={scenario.confidence}
            level={scenario.confidence_level}
          />
          <Mix mix={scenario.mix} />
        </div>
      </div>

      <Facts facts={scenario.facts} />

      <div className="scn-cols">
        <div>
          <div className="class-col-head">
            <span className="class-kana">測</span>
            <h3>Competing readings</h3>
          </div>
          {scenario.candidates.map((c, i) => (
            <Candidate key={c.id} cand={c} rank={i} max={top} />
          ))}
          <p className="muted mono scn-foot">
            ♪ sound the model heard · “” word in the transcript. Click a reading to
            see its evidence.
          </p>
        </div>
        <div>
          <div className="class-col-head">
            <span className="class-kana">筋</span>
            <h3>How the scene unfolds</h3>
          </div>
          <Storyline chapters={scenario.chapters} notable={scenario.notable} />
          {scenario.keywords.length > 0 && (
            <div className="scn-keywords">
              <span className="mono muted">recurring words</span>
              {scenario.keywords.map((k) => (
                <span key={k} className="chip">{k}</span>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
