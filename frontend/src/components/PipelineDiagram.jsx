const STATIONS = [
  { key: "listen", num: "01", title: "Listen", jp: "聴", note: "read waveform & shape" },
  { key: "classify", num: "02", title: "Classify", jp: "分", note: "AST · 527 sound events" },
  { key: "transcribe", num: "03", title: "Transcribe", jp: "言", note: "speech → text" },
  { key: "timeline", num: "04", title: "Timeline", jp: "時", note: "2-second windows" },
  { key: "predict", num: "05", title: "Predict", jp: "測", note: "infer the scenario" },
];

function statusGlyph(state) {
  if (state === "done") return "●";
  if (state === "start") return "◐";
  return "○";
}

export default function PipelineDiagram({ phases }) {
  return (
    <div className="pipeline">
      {STATIONS.map((s, i) => {
        const state = phases[s.key] || "idle";
        return (
          <div key={s.key} className="pipeline-row">
            <div className={`station station--${state}`}>
              <div className="station-top mono">
                <span className="station-num">{s.num}</span>
                <span className="station-glyph">{statusGlyph(state)}</span>
              </div>
              <div className="station-jp">{s.jp}</div>
              <div className="station-title">{s.title}</div>
              <div className="station-note muted mono">{s.note}</div>
            </div>
            {i < STATIONS.length - 1 && (
              <div
                className={`pipeline-link mono ${
                  phases[s.key] === "done" ? "is-lit" : ""
                }`}
              >
                ╴╴╴▶
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
}
