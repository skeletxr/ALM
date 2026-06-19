const CARDS = [
  {
    jp: "分",
    title: "Audio Spectrogram Transformer",
    sub: "MIT/ast-finetuned-audioset",
    body: "Turns the waveform into a spectrogram image, then a Vision-Transformer reads it like a picture — recognising up to 527 distinct sound events from Google's AudioSet.",
    where: "runs locally",
  },
  {
    jp: "言",
    title: "ElevenLabs · scribe_v1",
    sub: "primary speech-to-text",
    body: "A high-accuracy cloud model that converts spoken words into clean punctuated text. Used first whenever an API key is present.",
    where: "cloud api",
  },
  {
    jp: "声",
    title: "Google Web Speech",
    sub: "fallback speech-to-text",
    body: "A free recognition service used automatically if ElevenLabs is unavailable, so a transcript is still attempted.",
    where: "cloud api",
  },
  {
    jp: "時",
    title: "Two-second windows",
    sub: "the timeline engine",
    body: "The audio is sliced into 2-second pieces, each classified on its own, so you can see how the dominant sound shifts across time.",
    where: "runs locally",
  },
];

export default function ModelCards() {
  return (
    <div className="models">
      {CARDS.map((c) => (
        <div key={c.title} className="model-card">
          <div className="model-jp">{c.jp}</div>
          <h3 className="model-title">{c.title}</h3>
          <div className="model-sub mono muted">{c.sub}</div>
          <p className="model-body">{c.body}</p>
          <div className="model-where mono">{c.where}</div>
        </div>
      ))}
    </div>
  );
}
