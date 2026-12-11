import { useCallback, useRef, useState } from "react";
import { uploadAudio, streamUrl } from "../lib/api.js";

const PHASES = ["listen", "classify", "transcribe", "timeline", "predict"];

const emptyResult = () => ({
  meta: null,
  waveform: null,
  overall: null,
  transcription: null,
  timelineInit: null,
  scenario: null,
  segments: [],
  phases: PHASES.reduce((acc, p) => ({ ...acc, [p]: "idle" }), {}),
});

/**
 * Manages the full lifecycle: upload a file, open the SSE stream, and
 * accumulate each event into reactive state the panels subscribe to.
 *
 * status: "idle" | "uploading" | "streaming" | "done" | "error"
 */
export function useAnalysisStream() {
  const [status, setStatus] = useState("idle");
  const [error, setError] = useState(null);
  const [result, setResult] = useState(emptyResult);
  const esRef = useRef(null);

  const reset = useCallback(() => {
    if (esRef.current) esRef.current.close();
    esRef.current = null;
    setStatus("idle");
    setError(null);
    setResult(emptyResult());
  }, []);

  const start = useCallback(async (file) => {
    if (esRef.current) esRef.current.close();
    setResult(emptyResult());
    setError(null);
    setStatus("uploading");

    let jobId;
    try {
      jobId = await uploadAudio(file);
    } catch (e) {
      setError(e.message);
      setStatus("error");
      return;
    }

    setStatus("streaming");
    const es = new EventSource(streamUrl(jobId));
    esRef.current = es;

    const on = (name, handler) => es.addEventListener(name, handler);

    on("phase", (e) => {
      const { name, status: st } = JSON.parse(e.data);
      setResult((r) => ({ ...r, phases: { ...r.phases, [name]: st } }));
    });
    on("meta", (e) =>
      setResult((r) => ({ ...r, meta: JSON.parse(e.data) }))
    );
    on("waveform", (e) =>
      setResult((r) => ({ ...r, waveform: JSON.parse(e.data) }))
    );
    on("overall", (e) =>
      setResult((r) => ({ ...r, overall: JSON.parse(e.data) }))
    );
    on("transcription", (e) =>
      setResult((r) => ({ ...r, transcription: JSON.parse(e.data) }))
    );
    on("timeline_init", (e) =>
      setResult((r) => ({ ...r, timelineInit: JSON.parse(e.data) }))
    );
    on("segment", (e) => {
      const seg = JSON.parse(e.data);
      setResult((r) => ({ ...r, segments: [...r.segments, seg] }));
    });
    on("scenario", (e) =>
      setResult((r) => ({ ...r, scenario: JSON.parse(e.data) }))
    );
    on("done", () => {
      es.close();
      esRef.current = null;
      setStatus("done");
    });
    on("error", (e) => {
      let msg = "Stream error";
      try {
        msg = JSON.parse(e.data).message;
      } catch {
        /* native EventSource error has no data */
      }
      es.close();
      esRef.current = null;
      setError(msg);
      setStatus("error");
    });
  }, []);

  return { status, error, result, start, reset };
}
