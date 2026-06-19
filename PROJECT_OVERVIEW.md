# 🎧 ALM — Audio Analysis & Transcription Tool

> A Python-based audio intelligence pipeline that classifies sounds and transcribes speech from `.wav` files using local AI models and cloud APIs.

---

## What It Does

Given any `.wav` audio file, the tool produces:

1. **Total audio duration**
2. **Overall sound classification** — what types of sounds are present and with what confidence
3. **Speech transcription** — converts spoken words to text and saves them
4. **Per-segment timeline** — classifies the audio in 2-second windows to show what's happening at each moment

---

## How to Run

```bash
python transformer.py <path_to_audio.wav>
```

If no file is specified, it defaults to `cooked.wav`.

---

## Pipeline Breakdown

### Phase 1 — Audio Info
- Opens the `.wav` file using `soundfile`
- Prints total duration in seconds

### Phase 2 — Overall Audio Classification
- Uses the HuggingFace **Audio Spectrogram Transformer (AST)** model:
  `MIT/ast-finetuned-audioset-10-10-0.4593`
- Trained on Google's **AudioSet** — 527 audio event categories (speech, music, noise, machinery, animals, etc.)
- Analyzes the **entire file at once**
- Filters out predictions below **0.05% confidence**
- Prints a ranked label table with confidence scores

### Phase 3 — Speech Transcription (Two-Tier Fallback)

| Tier | Service | Type |
|------|---------|------|
| Primary | **ElevenLabs `scribe_v1`** | Cloud API (paid, high-accuracy) |
| Fallback | **Google Web Speech API** | Cloud API (free) |

- Transcribed text is saved to `transcription.txt`
- ElevenLabs key is loaded from `.env`

### Phase 4 — Segment-by-Segment Timeline
- Splits audio into **2-second chunks**
- Runs the AST classifier on each chunk individually
- Prints a timeline table: time range → top predicted label → confidence %
- Temporary segment files are created and deleted automatically

---

## AI Models Used

| Model | Purpose | Runs Where |
|-------|---------|------------|
| `MIT/ast-finetuned-audioset-10-10-0.4593` | Sound event classification | **Locally** (HuggingFace) |
| ElevenLabs `scribe_v1` | Speech-to-text (primary) | **Cloud** (API call) |
| Google Web Speech API | Speech-to-text (fallback) | **Cloud** (API call) |

---

## Output

| Output | Description |
|--------|-------------|
| Console | Full analysis report with tables |
| `transcription.txt` | Plain text of everything spoken in the audio |

---

## Dependencies

- `transformers` — HuggingFace model inference
- `soundfile` — reading/writing `.wav` files
- `numpy` — audio sample slicing for segments
- `speech_recognition` — Google fallback STT
- `requests` — ElevenLabs API calls
- `python-dotenv` — loading API key from `.env`

---

## Configuration

Create a `.env` file in the project root:

```
ELEVENLABS_API_KEY=your_key_here
```

---

## Project Files

```
ALM/
├── transformer.py        # Main script — all logic lives here
├── .env                  # ElevenLabs API key (not committed to git)
├── transcription.txt     # Output: speech transcription
├── cooked.wav            # Sample audio file
├── audio.wav             # Sample audio file
├── speed.wav             # Sample audio file
└── venv/                 # Python virtual environment
```

---

## Use Cases

- Analyzing phone call recordings
- Meeting/interview transcription + sound tagging
- Audio quality inspection (detecting noise, music, speech regions)
- Building a timeline of audio events in a long recording
