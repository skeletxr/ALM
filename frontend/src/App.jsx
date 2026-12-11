import { useAnalysisStream } from "./hooks/useAnalysisStream.js";
import Header from "./components/Header.jsx";
import UploadZone from "./components/UploadZone.jsx";
import PipelineDiagram from "./components/PipelineDiagram.jsx";
import WaveformPanel from "./components/WaveformPanel.jsx";
import MetaPanel from "./components/MetaPanel.jsx";
import ClassificationPanel from "./components/ClassificationPanel.jsx";
import TranscriptionPanel from "./components/TranscriptionPanel.jsx";
import TimelinePanel from "./components/TimelinePanel.jsx";
import ModelCards from "./components/ModelCards.jsx";
import Legend from "./components/Legend.jsx";
import ScenarioPanel from "./components/ScenarioPanel.jsx";

function Section({ kana, eyebrow, title, note, children }) {
  return (
    <section className="section">
      <div className="eyebrow">
        <span className="kana">{kana}</span>
        {eyebrow}
      </div>
      <h2 className="section-title">{title}</h2>
      {note && <p className="section-note">{note}</p>}
      {children}
    </section>
  );
}

const Divider = () => (
  <div className="divider">· ───────  ◌  ───────  ◍  ───────  ◌  ─────── ·</div>
);

export default function App() {
  const { status, error, result, start, reset } = useAnalysisStream();
  const busy = status === "uploading" || status === "streaming";
  const started = status !== "idle";

  const downloadReport = () => {
    const blob = new Blob([JSON.stringify(result, null, 2)], {
      type: "application/json",
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${result.meta?.filename || "audio"}.alm.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="app">
      <Header />

      <Section
        kana="始"
        eyebrow="begin"
        title="Offer a sound"
        note="Upload any recording — speech, music, ambience, a phone call. The machine listens once, then shows you everything it heard, separating the voices from the world around them."
      >
        <UploadZone onFile={start} busy={busy} fileName={result.meta?.filename} />
        {status === "uploading" && (
          <p className="muted mono status-line">↑ sending audio to the listener…</p>
        )}
        {error && (
          <p className="error mono">✕ {error}</p>
        )}
        {started && (
          <div className="toolbar">
            <Legend />
            <div className="toolbar-actions">
              {status === "done" && (
                <button onClick={downloadReport}>↓ download report</button>
              )}
              <button onClick={reset} disabled={busy}>
                ↺ start over
              </button>
            </div>
          </div>
        )}
      </Section>

      {started && (
        <Section
          kana="流"
          eyebrow="the pipeline"
          title="How the machine listens"
          note="Five quiet steps. Each lights as it completes — watch the sound travel through them."
        >
          <PipelineDiagram phases={result.phases} />
        </Section>
      )}

      {result.waveform && (
        <>
          <Divider />
          <Section
            kana="形"
            eyebrow="phase 01 · listen"
            title="The shape of the sound"
            note="The raw waveform, downsampled. As the timeline fills below, each moment is tinted by what was heard there."
          >
            <WaveformPanel
              waveform={result.waveform}
              segments={result.segments}
              duration={result.meta?.duration}
            />
            <MetaPanel meta={result.meta} />
          </Section>
        </>
      )}

      {result.overall && (
        <>
          <Divider />
          <Section
            kana="分"
            eyebrow="phase 02 · classify"
            title="Voices, and everything else"
            note="The AST model scores the whole recording against 527 possible sound events, here split into human voice versus the surrounding world."
          >
            <ClassificationPanel overall={result.overall} />
          </Section>
        </>
      )}

      {result.transcription && (
        <>
          <Divider />
          <Section
            kana="言"
            eyebrow="phase 03 · transcribe"
            title="What was said"
            note="Only the speech is turned into words — the non-speech sounds stay as colour and shape."
          >
            <TranscriptionPanel transcription={result.transcription} />
          </Section>
        </>
      )}

      {(result.timelineInit || result.segments.length > 0) && (
        <>
          <Divider />
          <Section
            kana="時"
            eyebrow="phase 04 · timeline"
            title="A timeline of moments"
            note="Two seconds at a time, classified independently and streamed in as they finish. Hover any block to see what was heard."
          >
            <TimelinePanel
              segments={result.segments}
              timelineInit={result.timelineInit}
              duration={result.meta?.duration}
            />
          </Section>
        </>
      )}

      {(result.scenario || result.phases.timeline === "done") && (
        <>
          <Divider />
          <Section
            kana="測"
            eyebrow="phase 05 · predict"
            title="What is going on here"
            note="Everything above — sounds, words, timing and energy — weighed together into a best guess at the scene, with the evidence for and against."
          >
            <ScenarioPanel
              scenario={result.scenario}
              pending={status === "streaming"}
            />
          </Section>
        </>
      )}

      <Divider />
      <Section
        kana="知"
        eyebrow="under the hood"
        title="The models at work"
        note="Nothing hidden — here is exactly what listened, and where it ran."
      >
        <ModelCards />
      </Section>

      <footer className="footer mono muted">
        ALM · audio language module· {new Date().getFullYear()}
        <br />
        <span className="footer-haiku">
          sound becomes silence —
          <br />
          the machine remembers it
          <br />
          as colour and word
        </span>
      </footer>
    </div>
  );
}
