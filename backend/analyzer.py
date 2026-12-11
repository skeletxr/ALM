"""
Streaming audio analysis pipeline.

Mirrors the four phases of the original CLI (ALM/transformer.py) but, instead of
printing tables, yields structured events one at a time so a web frontend can
render each phase live:

    meta -> waveform -> overall -> transcription -> segment (xN) -> scenario -> done

Each yielded item is a (event_name, data_dict) tuple. The model pipeline is
loaded once (module-level singleton) and reused across requests.
"""

import os
import math
import subprocess
import tempfile

import numpy as np
import soundfile as sf
import requests
import speech_recognition as sr
from dotenv import load_dotenv

from labels import group_for
from scenario import predict_scenario

load_dotenv()

# --- Paths -------------------------------------------------------------------

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_ALM_DIR = os.path.dirname(_THIS_DIR)

MODEL_ID = "MIT/ast-finetuned-audioset-10-10-0.4593"
SEGMENT_LENGTH = 2.0          # seconds per timeline chunk (matches the CLI)
SCORE_FLOOR = 0.0005          # same >0.05% filter as the CLI
WAVEFORM_BUCKETS = 800        # downsample resolution for the canvas waveform


def _find_ffmpeg():
    """Locate the ffmpeg.exe bundled inside the ALM folder, if present."""
    for root, _dirs, files in os.walk(_ALM_DIR):
        if "venv" in root.split(os.sep):
            continue
        if "ffmpeg.exe" in files:
            return os.path.join(root, "ffmpeg.exe")
    # Linux/macOS (e.g. a VPS): fall back to a system-wide ffmpeg on PATH.
    import shutil
    return shutil.which("ffmpeg")


_FFMPEG = _find_ffmpeg()

# The transformers audio pipeline decodes files via ffmpeg on PATH. Make the
# bundled ffmpeg discoverable so classification works without a system install.
if _FFMPEG:
    _ffmpeg_dir = os.path.dirname(_FFMPEG)
    if _ffmpeg_dir not in os.environ.get("PATH", ""):
        os.environ["PATH"] = _ffmpeg_dir + os.pathsep + os.environ.get("PATH", "")

# --- Model singleton ---------------------------------------------------------

_classifier = None


def get_classifier():
    """Load the AST audio-classification pipeline once and cache it."""
    global _classifier
    if _classifier is None:
        from transformers import pipeline
        _classifier = pipeline("audio-classification", model=MODEL_ID)
    return _classifier


def warm_up():
    """Eagerly load the model (called at server startup)."""
    get_classifier()


# --- Helpers -----------------------------------------------------------------

def _ensure_wav(path):
    """
    Return a path to a WAV soundfile can read. Non-wav inputs (mp3/m4a…) are
    converted to 16 kHz mono wav via the bundled ffmpeg. Returns
    (wav_path, is_temp).
    """
    ext = os.path.splitext(path)[1].lower()
    if ext in (".wav", ".flac", ".ogg"):
        return path, False

    if not _FFMPEG:
        raise RuntimeError(
            f"Cannot read '{ext}' files: ffmpeg not found. Upload a .wav file."
        )

    tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
    tmp.close()
    subprocess.run(
        [_FFMPEG, "-y", "-i", path, "-ac", "1", "-ar", "16000", tmp.name],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return tmp.name, True


def _compute_peaks(data):
    """Downsample a mono signal to WAVEFORM_BUCKETS normalized peak values."""
    if data.ndim > 1:
        data = data.mean(axis=1)
    n = len(data)
    if n == 0:
        return []
    bucket = max(1, n // WAVEFORM_BUCKETS)
    peaks = []
    for i in range(0, n, bucket):
        chunk = data[i:i + bucket]
        if len(chunk):
            peaks.append(float(np.max(np.abs(chunk))))
    peak_max = max(peaks) or 1.0
    return [round(p / peak_max, 4) for p in peaks]


def _label_item(item):
    """Attach the speech/music/sound group to a raw classifier result."""
    return {
        "label": item["label"],
        "score": round(float(item["score"]), 4),
        "group": group_for(item["label"]),
    }


# --- Transcription (two-tier fallback, same as the CLI) ----------------------

def _transcribe_elevenlabs(path):
    api_key = os.getenv("ELEVENLABS_API_KEY")
    if not api_key:
        return None, "no_key"
    url = "https://api.elevenlabs.io/v1/speech-to-text"
    try:
        with open(path, "rb") as fh:
            files = {"file": (os.path.basename(path), fh, "audio/wav")}
            resp = requests.post(
                url,
                headers={"xi-api-key": api_key},
                files=files,
                data={"model_id": "scribe_v1"},
                timeout=120,
            )
        if resp.status_code == 200:
            return resp.json().get("text", ""), None
        return None, f"API {resp.status_code}: {resp.text[:200]}"
    except Exception as e:  # noqa: BLE001
        return None, str(e)


def _transcribe_google(wav_path):
    recognizer = sr.Recognizer()
    try:
        with sr.AudioFile(wav_path) as source:
            recognizer.adjust_for_ambient_noise(source, duration=0.5)
            audio_data = recognizer.record(source)
        text = recognizer.recognize_google(audio_data, show_all=False)
        return text, None
    except sr.UnknownValueError:
        return None, "Could not understand the audio."
    except sr.RequestError as e:
        return None, f"Google request failed: {e}"
    except Exception as e:  # noqa: BLE001
        return None, str(e)


# --- Main streaming generator ------------------------------------------------

def analyze(path, original_name=None):
    """
    Yield (event, data) tuples describing the full analysis of `path`.
    """
    original_name = original_name or os.path.basename(path)
    wav_path, is_temp = _ensure_wav(path)
    temp_segments = []
    meta_p = waveform_p = overall_p = transcription_p = None
    seg_list = []

    try:
        # --- Phase 1: metadata + waveform -------------------------------------
        yield "phase", {"name": "listen", "status": "start"}
        data, samplerate = sf.read(wav_path)
        duration = len(data) / samplerate if samplerate else 0.0
        channels = 1 if data.ndim == 1 else data.shape[1]

        meta_p = {
            "filename": original_name,
            "duration": round(duration, 2),
            "samplerate": int(samplerate),
            "channels": int(channels),
            "filesize": os.path.getsize(path),
            "format": os.path.splitext(original_name)[1].lstrip(".").upper() or "WAV",
        }
        yield "meta", meta_p
        waveform_p = {
            "peaks": _compute_peaks(data),
            "duration": round(duration, 2),
        }
        yield "waveform", waveform_p
        yield "phase", {"name": "listen", "status": "done"}

        classifier = get_classifier()

        # --- Phase 2: overall classification ---------------------------------
        yield "phase", {"name": "classify", "status": "start"}
        try:
            result = classifier(wav_path)
            labels = [_label_item(it) for it in result if it["score"] > SCORE_FLOOR]
            overall_p = {"labels": labels}
        except Exception as e:  # noqa: BLE001
            overall_p = {"labels": [], "error": str(e)}
        yield "overall", overall_p
        yield "phase", {"name": "classify", "status": "done"}

        # --- Phase 3: transcription ------------------------------------------
        yield "phase", {"name": "transcribe", "status": "start"}
        text, err = _transcribe_elevenlabs(wav_path)
        engine = "elevenlabs"
        if not text:
            text, err = _transcribe_google(wav_path)
            engine = "google"
        if text:
            transcription_p = {"text": text, "engine": engine, "error": None}
        else:
            transcription_p = {"text": "", "engine": None, "error": err}
        yield "transcription", transcription_p
        yield "phase", {"name": "transcribe", "status": "done"}

        # --- Phase 4: per-segment timeline -----------------------------------
        yield "phase", {"name": "timeline", "status": "start"}
        num_segments = max(1, math.ceil(duration / SEGMENT_LENGTH))
        yield "timeline_init", {
            "segment_length": SEGMENT_LENGTH,
            "count": num_segments,
        }
        for i in range(num_segments):
            start_t = i * SEGMENT_LENGTH
            end_t = min((i + 1) * SEGMENT_LENGTH, duration)
            start_s = int(start_t * samplerate)
            end_s = int(end_t * samplerate)
            segment = data[start_s:end_s]
            if len(segment) == 0:
                continue
            tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
            tmp.close()
            temp_segments.append(tmp.name)
            sf.write(tmp.name, segment, samplerate)
            try:
                seg_result = classifier(tmp.name)
                top = seg_result[0]
                seg_payload = {
                    "index": i,
                    "start": round(start_t, 2),
                    "end": round(end_t, 2),
                    **_label_item(top),
                    # runner-ups feed the scenario engine (not shown in the timeline)
                    "alts": [_label_item(a) for a in seg_result[1:4]],
                }
                seg_list.append(seg_payload)
                yield "segment", seg_payload
            except Exception as e:  # noqa: BLE001
                yield "segment", {
                    "index": i,
                    "start": round(start_t, 2),
                    "end": round(end_t, 2),
                    "label": "error",
                    "score": 0.0,
                    "group": "sound",
                    "error": str(e),
                }
        yield "phase", {"name": "timeline", "status": "done"}

        # --- Phase 5: scenario prediction ------------------------------------
        yield "phase", {"name": "predict", "status": "start"}
        try:
            yield "scenario", predict_scenario(
                meta=meta_p,
                waveform=waveform_p,
                overall=overall_p,
                transcription=transcription_p,
                segments=seg_list,
            )
        except Exception as e:  # noqa: BLE001
            yield "scenario", {"error": str(e)}
        yield "phase", {"name": "predict", "status": "done"}

        yield "done", {"segments": num_segments}

    finally:
        for f in temp_segments:
            if os.path.exists(f):
                os.remove(f)
        if is_temp and os.path.exists(wav_path):
            os.remove(wav_path)
