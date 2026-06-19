const ITEMS = [
  { group: "speech", kana: "声", label: "Voice & Speech" },
  { group: "music", kana: "音楽", label: "Music" },
  { group: "sound", kana: "音", label: "Sounds & Ambience" },
];

export default function Legend() {
  return (
    <div className="legend mono">
      {ITEMS.map((it) => (
        <span key={it.group} className={`legend-item is-${it.group}`}>
          <span className="dot" />
          <span className="legend-kana">{it.kana}</span>
          {it.label}
        </span>
      ))}
    </div>
  );
}
