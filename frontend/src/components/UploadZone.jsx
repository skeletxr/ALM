import { useRef, useState } from "react";

function prettySize(bytes) {
  if (!bytes) return "";
  const kb = bytes / 1024;
  if (kb < 1024) return `${kb.toFixed(0)} KB`;
  return `${(kb / 1024).toFixed(1)} MB`;
}

export default function UploadZone({ onFile, busy, fileName }) {
  const inputRef = useRef(null);
  const [dragging, setDragging] = useState(false);
  const [picked, setPicked] = useState(null);

  const handleFiles = (files) => {
    const file = files?.[0];
    if (!file) return;
    setPicked(file);
    onFile(file);
  };

  return (
    <div
      className={`upload ${dragging ? "is-drag" : ""} ${busy ? "is-busy" : ""}`}
      onDragOver={(e) => {
        e.preventDefault();
        setDragging(true);
      }}
      onDragLeave={() => setDragging(false)}
      onDrop={(e) => {
        e.preventDefault();
        setDragging(false);
        if (!busy) handleFiles(e.dataTransfer.files);
      }}
      onClick={() => !busy && inputRef.current?.click()}
      role="button"
      tabIndex={0}
    >
      <input
        ref={inputRef}
        type="file"
        accept="audio/*,.wav,.mp3,.m4a,.flac,.ogg"
        hidden
        onChange={(e) => handleFiles(e.target.files)}
      />

      <pre className="upload-frame mono">{`╭─────────────────────────────────────────────╮
│                                             │
│                   ◌  ◍  ◌                    │
│                                             │
╰─────────────────────────────────────────────╯`}</pre>

      {picked || fileName ? (
        <div className="upload-body">
          <p className="upload-file mono">
            ♪ {fileName || picked?.name}{" "}
            <span className="muted">{prettySize(picked?.size)}</span>
          </p>
          <p className="muted upload-hint">
            {busy ? "listening…" : "drop another to begin again"}
          </p>
        </div>
      ) : (
        <div className="upload-body">
          <p className="upload-haiku">
            a quiet sound waits —
            <br />
            drop it here, and watch it bloom
            <br />
            into voice and noise
          </p>
          <p className="muted upload-hint mono">
            drag &amp; drop · or click to choose · wav · mp3 · m4a · flac
          </p>
        </div>
      )}
    </div>
  );
}
