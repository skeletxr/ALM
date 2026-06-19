function Bar({ item, max }) {
  const pct = Math.max(2, (item.score / max) * 100);
  return (
    <div className={`bar-row is-${item.group}`}>
      <div className="bar-label">
        <span className="dot" />
        <span className="bar-name">{item.label}</span>
      </div>
      <div className="bar-track">
        <div className="bar-fill" style={{ width: `${pct}%` }} />
      </div>
      <span className="bar-score mono">{(item.score * 100).toFixed(2)}%</span>
    </div>
  );
}

function Column({ title, kana, items }) {
  const max = items.length ? Math.max(...items.map((i) => i.score)) : 1;
  return (
    <div className="class-col">
      <div className="class-col-head">
        <span className="class-kana">{kana}</span>
        <h3>{title}</h3>
        <span className="muted mono class-count">{items.length}</span>
      </div>
      {items.length ? (
        items.map((it) => <Bar key={it.label} item={it} max={max} />)
      ) : (
        <p className="muted class-empty mono">— none detected —</p>
      )}
    </div>
  );
}

export default function ClassificationPanel({ overall }) {
  if (!overall) return null;
  const labels = overall.labels || [];
  const speech = labels.filter((l) => l.group === "speech");
  const nonSpeech = labels.filter((l) => l.group !== "speech");

  if (overall.error) {
    return <p className="muted mono">Classification error: {overall.error}</p>;
  }

  return (
    <div className="class-grid">
      <Column title="Voices & Speech" kana="声" items={speech} />
      <Column title="Sounds & Ambience" kana="音" items={nonSpeech} />
    </div>
  );
}
