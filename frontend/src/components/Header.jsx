const WORDMARK = String.raw`
    █████╗  ██╗      ███╗   ███╗
   ██╔══██╗ ██║      ████╗ ████║
   ███████║ ██║      ██╔████╔██║
   ██╔══██║ ██║      ██║╚██╔╝██║
   ██║  ██║ ███████╗ ██║ ╚═╝ ██║
   ╚═╝  ╚═╝ ╚══════╝ ╚═╝     ╚═╝`;

export default function Header() {
  return (
    <header className="header">
      <pre className="wordmark" aria-label="ALM">
        {WORDMARK}
      </pre>
      <div className="header-meta">
        <span className="kana-stack">
          <span>音</span>
          <span>声</span>
        </span>
        <div>
          <h1 className="tagline">Audio Language Module</h1>
          <p className="subtitle mono">
            listening to sound &amp; speech · one breath at a time
          </p>
        </div>
      </div>
      <div className="divider">· ─────────────  ✦  ───────────── ·</div>
    </header>
  );
}
