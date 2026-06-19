# ALM Web — Japandi Audio Intelligence Frontend

A calm, artistic web frontend over the original `transformer.py` pipeline. Upload
audio and watch a zen, paper-textured page reveal — live, phase by phase — the
waveform, sound classification (voices vs everything else), speech transcript, and
a streaming 2-second timeline.

```
frontend/   React + Vite single-page app (Japandi theme)
backend/    FastAPI server: upload + Server-Sent-Events stream
```

The four analysis phases match the CLI exactly:
**Listen → Classify (AST · 527 AudioSet labels) → Transcribe (ElevenLabs → Google) → Timeline.**

---

## Run it (development)

Two terminals. (Windows PowerShell — run each line separately; `&&` is not valid in PS 5.1.)

**1 · Backend** (loads the AST model once on startup):

```powershell
cd ALM\backend
..\venv\Scripts\python.exe -m pip install -r requirements.txt   # first time only
..\venv\Scripts\python.exe -m uvicorn app:app --port 8000
```

Wait for `Application startup complete` (first ever run downloads the model).

**2 · Frontend:**

```powershell
cd ALM\frontend
npm install            # first time only
npm run dev            # → http://localhost:5180  (proxies /api to :8000)
```

Open **http://localhost:5180** and drop in a sample (`audio.wav`, `cooked.wav`, `speed.wav`).

---

## Run it (single process, for the demo)

Build the frontend once; the backend then serves it at `/`:

```powershell
cd ALM\frontend
npm run build
cd ..\backend
..\venv\Scripts\python.exe -m uvicorn app:app --port 8000
# open http://localhost:8000
```

---

## How the speech / non-speech split works

`backend/labels.py` maps every AudioSet label to one of three groups, used as
color families across the whole UI:

| group  | meaning              | colour |
|--------|----------------------|--------|
| speech | human voice & speech | indigo |
| music  | music & instruments  | sage   |
| sound  | ambience, noise, …   | clay   |

---

## Notes

- `ELEVENLABS_API_KEY` is read from `ALM/.env`. Without it, transcription falls
  back to Google automatically and the engine badge reflects which was used.
- Non-`.wav` uploads (mp3/m4a) are converted via the bundled ffmpeg in `ALM/`.
- Per-segment AST inference on CPU is intentionally gradual — segments stream into
  the timeline one by one, which is the visual payoff.
