function prettySize(bytes) {
  if (!bytes) return "—";
  const kb = bytes / 1024;
  return kb < 1024 ? `${kb.toFixed(0)} KB` : `${(kb / 1024).toFixed(1)} MB`;
}

export default function MetaPanel({ meta }) {
  if (!meta) return null;
  const items = [
    { k: "duration", label: "Duration", value: `${meta.duration.toFixed(2)} s` },
    { k: "rate", label: "Sample rate", value: `${(meta.samplerate / 1000).toFixed(1)} kHz` },
    { k: "channels", label: "Channels", value: meta.channels === 1 ? "Mono" : `${meta.channels} ch` },
    { k: "format", label: "Format", value: meta.format },
    { k: "size", label: "File size", value: prettySize(meta.filesize) },
  ];

  return (
    <div className="meta">
      {items.map((it) => (
        <div key={it.k} className="meta-card">
          <div className="meta-label mono muted">{it.label}</div>
          <div className="meta-value">{it.value}</div>
        </div>
      ))}
    </div>
  );
}
