"""
Scenario prediction engine.

Fuses everything the pipeline captured about a recording — AudioSet label
scores (whole clip), per-2s segment labels, the speech transcript and the
waveform energy — into a single "what is going on here?" prediction:

    * ranked candidate scenarios with confidence
    * a written description of the scene
    * a fact grid (setting, people, mood, energy, pace)
    * the evidence behind the call (sounds + words that voted for it)
    * a chaptered narrative of how the scene evolves over time
    * notable one-off events

It is deterministic and runs offline (no API key). Scores come from weighted
cue matching, so every prediction is explainable via its `evidence` list.
"""

from __future__ import annotations

import math
import re
from collections import Counter

# ---------------------------------------------------------------------------
# Scenario catalog
#   sounds : (label substring, weight)   matched against AudioSet labels
#   words  : transcript keywords (whole-word) — each hit adds a small vote
#   setting: where this usually happens
# ---------------------------------------------------------------------------

SCENARIOS = {
    "phone_call": {
        "name": "A phone call",
        "kana": "電話",
        "setting": "Remote / on a device",
        "sounds": [("telephone", 1.0), ("ringtone", 0.9), ("dial tone", 0.9),
                   ("busy signal", 0.8), ("speech synthesizer", 0.3)],
        "words": ["hello", "hi", "can you hear", "are you there", "calling", "call you",
                  "call me", "bye", "speaking", "hold on", "voicemail", "line"],
        "blurb": "Someone is on a call. The voice carries the tell-tale compressed, "
                 "single-sided character of a phone line.",
    },
    "conversation": {
        "name": "A conversation between people",
        "kana": "会話",
        "setting": "Indoors, close quarters",
        "sounds": [("conversation", 1.2), ("male speech", 0.5), ("female speech", 0.5),
                   ("child speech", 0.4), ("laughter", 0.4), ("chuckle", 0.3),
                   ("babbling", 0.4)],
        "words": ["you", "i think", "yeah", "okay", "right", "well", "so", "what",
                  "really", "know", "mean", "oh", "sure"],
        "blurb": "People are talking with one another — an exchange rather than a "
                 "performance, with natural turn-taking.",
    },
    "speech_monologue": {
        "name": "A single person speaking or presenting",
        "kana": "独白",
        "setting": "Indoors, one speaker",
        "sounds": [("narration", 1.1), ("monologue", 1.1), ("speech", 0.6),
                   ("male speech", 0.4), ("female speech", 0.4)],
        "words": ["welcome", "today", "let me", "we will", "i will", "first", "second",
                  "finally", "next", "important", "introduce", "present", "explain",
                  "lecture", "tutorial", "video", "everyone", "folks", "guys"],
        "blurb": "One voice carries the recording — a talk, a explanation, narration "
                 "or a recorded message addressed to a listener.",
    },
    "demo": {
        "name": "A demonstration or how-to video",
        "kana": "実演",
        "setting": "Indoors · a presenter and props",
        "sounds": [("narration", 0.8), ("monologue", 0.6), ("speech", 0.35),
                   ("power tool", 0.5), ("explosion", 0.4), ("boom", 0.3), ("sound effect", 0.5),
                   ("frying", 0.3), ("chopping", 0.3), ("music", 0.25), ("drill", 0.3)],
        "words": ["let's", "lets", "show you", "watch", "how to", "step", "now we", "make",
                  "making", "try", "here we", "going to", "ready", "bring it", "all right",
                  "look", "check", "this is", "build", "experiment", "test", "challenge"],
        "blurb": "A presenter walks through doing something while sound effects and "
                 "props punctuate it — the shape of a tutorial, challenge or demo video.",
    },
    "cooking": {
        "name": "Cooking in a kitchen",
        "kana": "料理",
        "setting": "Indoors · kitchen",
        "sounds": [("frying", 1.3), ("sizzle", 1.3), ("boiling", 1.1), ("cutlery", 0.9),
                   ("dishes", 0.9), ("pots", 0.9), ("pans", 0.9), ("microwave", 0.8),
                   ("chopping", 1.2), ("water tap", 0.7), ("sink", 0.7), ("blender", 0.9),
                   ("liquid", 0.4), ("pour", 0.5), ("clatter", 0.4), ("steam", 0.6),
                   ("kettle", 0.8), ("whisk", 0.7), ("food", 0.6)],
        "words": ["pizza", "dough", "cheese", "cook", "cooking", "recipe", "stir", "pan", "oil", "boil", "salt",
                  "pepper", "onion", "garlic", "chop", "add", "minutes", "heat",
                  "kitchen", "dinner", "lunch", "oven", "bake", "fry", "sauce"],
        "blurb": "Kitchen sounds dominate — heat, liquid and utensils — the texture of "
                 "someone preparing food.",
    },
    "traffic": {
        "name": "On or beside a road",
        "kana": "道路",
        "setting": "Outdoors / in a vehicle",
        "sounds": [("vehicle", 0.9), ("car", 0.7), ("engine", 0.9), ("traffic", 1.2),
                   ("truck", 0.9), ("bus", 0.8), ("motorcycle", 0.9), ("car passing", 1.1),
                   ("honk", 1.0), ("horn", 0.9), ("idling", 0.8), ("tire", 0.6),
                   ("accelerating", 0.8), ("skidding", 0.7), ("road", 0.5)],
        "words": ["drive", "driving", "road", "traffic", "car", "turn", "left", "right",
                  "highway", "gps", "stop", "light", "street", "parking"],
        "blurb": "Engines and passing vehicles set the scene — either at the roadside "
                 "or from inside a moving car.",
    },
    "transit": {
        "name": "Travelling by train, plane or boat",
        "kana": "移動",
        "setting": "In transit",
        "sounds": [("train", 1.2), ("railway", 1.1), ("rail transport", 1.1),
                   ("subway", 1.0), ("aircraft", 1.2), ("airplane", 1.2), ("jet engine", 1.0),
                   ("helicopter", 1.0), ("boat", 0.9), ("ship", 0.9), ("motorboat", 0.9),
                   ("sailboat", 0.8)],
        "words": ["platform", "station", "flight", "boarding", "passengers", "captain",
                  "gate", "ticket", "train", "plane", "arrival", "departure"],
        "blurb": "A large moving machine hums throughout — the steady drone of a "
                 "train, aircraft or vessel.",
    },
    "nature": {
        "name": "Outdoors in nature",
        "kana": "自然",
        "setting": "Outdoors · natural",
        "sounds": [("bird", 1.2), ("wind", 0.9), ("rain", 1.1), ("stream", 1.0),
                   ("waterfall", 1.0), ("ocean", 1.0), ("waves", 0.9), ("surf", 0.9),
                   ("insect", 0.9), ("cricket", 1.0), ("frog", 1.0), ("thunder", 0.9),
                   ("rustling leaves", 1.1), ("fire", 0.5), ("crackle", 0.6), ("owl", 0.9),
                   ("rooster", 0.9), ("crow", 0.9), ("chirp", 1.0)],
        "words": ["birds", "forest", "river", "lake", "beach", "mountain", "walk",
                  "hike", "trees", "nature", "rain", "wind"],
        "blurb": "The natural world is speaking — wind, water, animals — with little "
                 "mechanical intrusion.",
    },
    "music": {
        "name": "Music being played or listened to",
        "kana": "音楽",
        "setting": "Anywhere · a recording or a room",
        "sounds": [("music", 1.2), ("musical instrument", 0.9), ("guitar", 1.0),
                   ("piano", 1.0), ("drum", 0.9), ("violin", 0.9), ("synthesizer", 0.8),
                   ("pop music", 1.0), ("rock music", 1.0), ("hip hop", 1.0),
                   ("electronic music", 1.0), ("jazz", 1.0), ("classical", 1.0),
                   ("orchestra", 1.0), ("bass", 0.6), ("melody", 0.9), ("flute", 0.9),
                   ("saxophone", 0.9), ("trumpet", 0.9), ("techno", 1.0), ("ambient music", 1.0)],
        "words": ["song", "lyrics", "album", "playlist", "track", "beat", "melody"],
        "blurb": "Music carries the recording — a track, a live performance or "
                 "something playing in the room.",
    },
    "singing": {
        "name": "Someone singing",
        "kana": "歌",
        "setting": "Performance / karaoke / at home",
        "sounds": [("singing", 1.5), ("choir", 1.1), ("vocal music", 1.2), ("a capella", 1.2),
                   ("rapping", 1.0), ("humming", 0.8), ("yodeling", 1.0), ("chant", 0.8),
                   ("male singing", 1.0), ("female singing", 1.0), ("child singing", 1.0)],
        "words": ["la la", "oh oh", "baby", "tonight", "heart", "love"],
        "blurb": "A voice is carrying melody rather than speech — singing, chanting "
                 "or rapping.",
    },
    "crowd": {
        "name": "A busy public place or crowd",
        "kana": "雑踏",
        "setting": "Public space",
        "sounds": [("crowd", 1.3), ("hubbub", 1.3), ("chatter", 1.1), ("cheering", 1.0),
                   ("applause", 1.0), ("clapping", 0.8), ("booing", 0.8), ("children playing", 0.9),
                   ("shout", 0.4), ("whoop", 0.5), ("walk, footsteps", 0.3)],
        "words": ["everybody", "welcome", "ladies", "gentlemen", "excuse me", "please",
                  "announcement", "attention"],
        "blurb": "Many overlapping voices form a murmur — a café, street, venue or "
                 "gathering where no single person leads.",
    },
    "event_applause": {
        "name": "A live event or performance",
        "kana": "催事",
        "setting": "Auditorium / venue",
        "sounds": [("applause", 1.4), ("cheering", 1.2), ("clapping", 1.0), ("crowd", 0.7),
                   ("whistle", 0.4), ("laughter", 0.4), ("microphone", 0.6), ("public address", 0.9)],
        "words": ["thank you", "please welcome", "give it up", "ladies and gentlemen",
                  "stage", "audience"],
        "blurb": "An audience is reacting — applause, cheers or laughter punctuate a "
                 "speaker or performer.",
    },
    "home_activity": {
        "name": "Everyday activity around the home",
        "kana": "家庭",
        "setting": "Indoors · home",
        "sounds": [("door", 0.9), ("knock", 0.9), ("footsteps", 0.9), ("walk, footsteps", 0.9),
                   ("television", 0.8), ("vacuum cleaner", 1.1), ("washing machine", 1.0),
                   ("toilet flush", 0.9), ("bathtub", 0.9), ("shower", 0.9), ("faucet", 0.8),
                   ("drawer", 0.8), ("cupboard", 0.8), ("zipper", 0.6), ("scissors", 0.6),
                   ("clock", 0.6), ("tick", 0.5), ("hair dryer", 0.9), ("toothbrush", 0.8),
                   ("squeak", 0.5), ("rustle", 0.5), ("thump", 0.4), ("air conditioning", 0.6),
                   ("mechanical fan", 0.6), ("white noise", 0.3), ("inside, small room", 0.8)],
        "words": ["home", "house", "room", "door", "bed", "bathroom", "sleep", "morning"],
        "blurb": "Small domestic noises — doors, steps, appliances — suggest someone "
                 "going about life at home.",
    },
    "office": {
        "name": "Working at a desk or office",
        "kana": "仕事",
        "setting": "Indoors · office",
        "sounds": [("typing", 1.3), ("computer keyboard", 1.3), ("typewriter", 1.0),
                   ("mouse click", 1.0), ("click", 0.6), ("printer", 1.0), ("telephone", 0.5),
                   ("inside, large room", 0.6), ("inside, small room", 0.4), ("pen", 0.5),
                   ("writing", 0.6)],
        "words": ["meeting", "project", "deadline", "email", "client", "report",
                  "schedule", "team", "agenda", "update", "manager", "office", "work"],
        "blurb": "Keyboards, clicks and measured voices point to a workplace, "
                 "possibly a meeting or a focused working session.",
    },
    "meeting": {
        "name": "A meeting or group discussion",
        "kana": "会議",
        "setting": "Indoors · room or video call",
        "sounds": [("conversation", 0.9), ("speech", 0.5), ("inside, large room", 0.7),
                   ("inside, small room", 0.4), ("typing", 0.5), ("computer keyboard", 0.5)],
        "words": ["meeting", "agenda", "action item", "next steps", "project", "team",
                  "deadline", "update", "discuss", "budget", "client", "review",
                  "quarter", "proposal", "feedback"],
        "blurb": "A structured exchange between colleagues — updates, decisions and "
                 "responses passed around a room or a video call.",
    },
    "tv_media": {
        "name": "A TV, radio or video playing",
        "kana": "放送",
        "setting": "Indoors · media playback",
        "sounds": [("television", 1.4), ("radio", 1.3), ("speech synthesizer", 0.8),
                   ("narration", 0.6), ("music", 0.4), ("explosion", 0.3), ("gunshot", 0.3),
                   ("sound effect", 0.5)],
        "words": ["breaking news", "tonight", "episode", "channel", "subscribe",
                  "weather", "broadcast", "news"],
        "blurb": "The audio has a produced, broadcast quality — narration, effects "
                 "and music rather than a live room.",
    },
    "alarm": {
        "name": "An alarm or emergency",
        "kana": "警報",
        "setting": "Urgent situation",
        "sounds": [("siren", 1.4), ("alarm", 1.3), ("smoke detector", 1.3), ("fire alarm", 1.4),
                   ("civil defense", 1.3), ("emergency vehicle", 1.3), ("ambulance", 1.3),
                   ("police car", 1.3), ("fire engine", 1.3), ("buzzer", 0.9),
                   ("beep", 0.6), ("explosion", 0.9), ("gunshot", 1.0), ("screaming", 0.9),
                   ("glass", 0.4), ("smash", 0.5)],
        "words": ["help", "fire", "emergency", "police", "danger", "run", "ambulance"],
        "blurb": "Warning tones or sudden loud events interrupt the scene — "
                 "something urgent is happening or being signalled.",
    },
    "argument": {
        "name": "A heated or raised-voice exchange",
        "kana": "口論",
        "setting": "Indoors / public",
        "sounds": [("shout", 1.4), ("yell", 1.4), ("screaming", 1.2), ("bellow", 1.0),
                   ("whoop", 0.4), ("crying", 0.5), ("groan", 0.3)],
        "words": ["stop", "shut up", "don't", "never", "hate", "liar", "angry", "sorry",
                  "why", "enough", "leave me"],
        "blurb": "Voices are raised and sharp — shouting, urgency or conflict colours "
                 "the exchange.",
    },
    "animals": {
        "name": "Animals nearby",
        "kana": "動物",
        "setting": "Home / outdoors",
        "sounds": [("dog", 1.3), ("bark", 1.3), ("cat", 1.2), ("meow", 1.2), ("purr", 1.1),
                   ("growl", 0.8), ("livestock", 1.0), ("cattle", 1.0), ("horse", 1.0),
                   ("pig", 1.0), ("sheep", 1.0), ("goat", 1.0), ("animal", 0.8),
                   ("howl", 0.9), ("whimper", 0.9), ("hiss", 0.5)],
        "words": ["dog", "cat", "puppy", "kitty", "good boy", "good girl", "pet"],
        "blurb": "An animal is audibly present and often the focus — a pet at home "
                 "or livestock outdoors.",
    },
    "baby_child": {
        "name": "A baby or young children",
        "kana": "子供",
        "setting": "Home / play area",
        "sounds": [("baby cry", 1.4), ("infant cry", 1.4), ("baby laughter", 1.3),
                   ("child speech", 1.1), ("children playing", 1.2), ("giggle", 0.9),
                   ("crying, sobbing", 0.7), ("whimper", 0.5), ("babbling", 0.7)],
        "words": ["baby", "mama", "mommy", "daddy", "sweetie", "bedtime", "toy"],
        "blurb": "Young voices — crying, laughter or play — shape the scene.",
    },
    "workshop": {
        "name": "Tools, construction or a workshop",
        "kana": "工事",
        "setting": "Workshop / building site",
        "sounds": [("drill", 1.2), ("hammer", 1.2), ("sawing", 1.2), ("power tool", 1.3),
                   ("jackhammer", 1.3), ("sanding", 1.0), ("tools", 1.0), ("chainsaw", 1.2),
                   ("lawn mower", 1.0), ("engine", 0.4), ("filing", 0.9), ("whir", 0.4),
                   ("ratchet", 0.8), ("hammering", 1.2)],
        "words": ["drill", "hammer", "saw", "build", "install", "measure", "screw", "tools",
                  "power tools", "power tool", "chainsaw", "grinder"],
        "blurb": "Mechanical, percussive work sounds — someone building, repairing "
                 "or operating machinery.",
    },
    "water": {
        "name": "Running or splashing water",
        "kana": "水音",
        "setting": "Bathroom / outdoors",
        "sounds": [("water", 1.0), ("splash", 1.1), ("pour", 0.9), ("drip", 0.9),
                   ("stream", 0.8), ("trickle", 0.9), ("gurgling", 0.9), ("waterfall", 0.9),
                   ("rain", 0.6), ("shower", 0.8), ("bathtub", 0.8), ("faucet", 0.8)],
        "words": ["water", "wash", "shower", "rinse", "pour"],
        "blurb": "Water is the main voice in the scene — flowing, dripping or splashing.",
    },
    "quiet_ambience": {
        "name": "Quiet room tone / near silence",
        "kana": "静寂",
        "setting": "Quiet space",
        "sounds": [("silence", 1.5), ("white noise", 0.9), ("pink noise", 0.9),
                   ("static", 0.8), ("hum", 0.7), ("noise", 0.5), ("background noise", 0.8),
                   ("environmental noise", 0.8), ("inside, small room", 0.5),
                   ("mains hum", 0.8), ("buzz", 0.4)],
        "words": [],
        "blurb": "Very little is happening — a quiet space dominated by room tone "
                 "or low background noise.",
    },
}

# Settings inferred from the families of sound that are present (secondary to
# the winning scenario — the "where" can be richer than the "what").
ENVIRONMENT_CUES = [
    ("Inside a vehicle or beside a road", ("vehicle", "engine", "traffic", "car", "road", "truck", "bus")),
    ("Outdoors", ("wind", "bird", "rain", "stream", "insect", "outside", "thunder", "ocean", "crow", "rooster")),
    ("Indoors, small room", ("inside, small room", "door", "cupboard", "drawer", "tap", "faucet", "clock")),
    ("Indoors, large or echoing space", ("inside, large room", "reverberation", "echo", "hall")),
    ("In a kitchen", ("frying", "sizzle", "dishes", "pots", "cutlery", "microwave", "boiling", "chopping")),
    ("At a workstation", ("typing", "computer keyboard", "mouse click", "printer")),
    ("In a public place", ("crowd", "hubbub", "chatter", "applause", "cheering")),
]

MOOD_LEXICON = {
    "warm / positive": {"laugh", "giggle", "chuckle", "cheer", "applause", "thank", "love",
                        "great", "wonderful", "happy", "glad", "nice", "good", "haha", "awesome"},
    "tense / negative": {"shout", "yell", "scream", "siren", "alarm", "cry", "angry", "hate",
                         "stop", "never", "help", "sorry", "problem", "worry", "bad", "wrong"},
    "calm / reflective": {"ambient", "rain", "stream", "wind", "silence", "hum", "purr", "gentle",
                          "quiet", "peace", "relax", "breath", "bird"},
}

STOPWORDS = set(
    "the a an and or of to in is it that this was for on with as at be are i you he she we they "
    "my your his her our their me him them us but if so not no do does did have has had just".split()
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s.lower()).strip()


def _clamp01(x: float) -> float:
    return max(0.0, min(1.0, x))


def _fmt_time(t: float) -> str:
    t = max(0.0, t)
    m, s = divmod(int(round(t)), 60)
    return f"{m}:{s:02d}" if m else f"{s}s"


def _label_evidence(overall, segments):
    """
    Combine whole-clip scores and segment prevalence into one evidence score
    per label: how strongly, and how persistently, was this sound heard?
    """
    ev = {}
    for it in overall or []:
        ev[_norm(it["label"])] = float(it["score"])

    n = max(1, len(segments))
    seg_hits = Counter()
    seg_mass = Counter()
    for s in segments:
        pool = [{"label": s["label"], "score": s["score"]}] + list(s.get("alts") or [])
        for a in pool:
            k = _norm(a["label"])
            seg_hits[k] += 1
            seg_mass[k] += float(a["score"])

    for k, hits in seg_hits.items():
        prevalence = hits / n
        mean_score = seg_mass[k] / hits
        persistent = prevalence * mean_score
        ev[k] = max(ev.get(k, 0.0), persistent, ev.get(k, 0.0) * 0.5 + persistent * 0.5)

    return ev


_TAG_RE = re.compile(r"[\[\(\*]\s*([A-Za-z][A-Za-z ,'\-]{2,28}?)\s*[\]\)\*]")


def _tag_events(text: str):
    """Speech-to-text often marks audio events inline: [explosion], (laughter)."""
    return [_norm(m) for m in _TAG_RE.findall(text or "")]


def _tokens(text: str):
    return re.findall(r"[a-z']+", text.lower())


def _word_hits(text: str, words):
    """Count transcript keyword matches. Multi-word cues match as phrases."""
    low = " " + _norm(re.sub(r"[^\w\s']", " ", text)) + " "
    found = []
    for w in words:
        pat = " " + w + " "
        c = low.count(pat)
        if c:
            found.append((w, c))
    return found


# ---------------------------------------------------------------------------
# Feature extraction
# ---------------------------------------------------------------------------

def _structure(segments, overall, peaks, duration):
    groups = Counter(s.get("group", "sound") for s in segments)
    n = max(1, len(segments))
    speech_ratio = groups["speech"] / n
    music_ratio = groups["music"] / n

    # Fall back on whole-clip scores when no segments are available.
    if not segments and overall:
        tot = sum(i["score"] for i in overall) or 1.0
        speech_ratio = sum(i["score"] for i in overall if i["group"] == "speech") / tot
        music_ratio = sum(i["score"] for i in overall if i["group"] == "music") / tot

    switches = sum(
        1 for a, b in zip(segments, segments[1:]) if a.get("group") != b.get("group")
    )
    switch_rate = switches / max(1, n - 1)

    label_switches = sum(
        1 for a, b in zip(segments, segments[1:]) if a.get("label") != b.get("label")
    )
    label_churn = label_switches / max(1, n - 1)

    peaks = peaks or []
    mean_energy = sum(peaks) / len(peaks) if peaks else 0.0
    if peaks:
        var = sum((p - mean_energy) ** 2 for p in peaks) / len(peaks)
        dynamics = math.sqrt(var)
        quiet = sum(1 for p in peaks if p < 0.08) / len(peaks)
        # Burstiness: how much of the clip is "loud"
        loud = sum(1 for p in peaks if p > 0.6) / len(peaks)
    else:
        dynamics = quiet = loud = 0.0

    return {
        "speech_ratio": speech_ratio,
        "music_ratio": music_ratio,
        "sound_ratio": max(0.0, 1.0 - speech_ratio - music_ratio),
        "switch_rate": switch_rate,
        "label_churn": label_churn,
        "mean_energy": mean_energy,
        "dynamics": dynamics,
        "quiet_ratio": quiet,
        "loud_ratio": loud,
        "duration": duration or 0.0,
    }


# ---------------------------------------------------------------------------
# Scoring
# ---------------------------------------------------------------------------

def _score_scenarios(ev, text, feat):
    results = []
    transcript_words = len(_tokens(text)) if text else 0

    for sid, sc in SCENARIOS.items():
        score = 0.0
        evidence = []

        # 1. Sound cues: for each cue take the strongest matching label.
        for cue, weight in sc["sounds"]:
            best_label, best = None, 0.0
            for lab, val in ev.items():
                if cue in lab and val > best:
                    best_label, best = lab, val
            if best_label and best >= 0.02:
                contrib = weight * math.sqrt(best)      # sqrt: soften dominance of one big label
                score += contrib
                evidence.append({
                    "kind": "sound", "text": best_label, "strength": round(best, 4),
                    "weight": round(contrib, 3),
                })

        # 2. Transcript cues
        if text and sc["words"]:
            hits = _word_hits(text, sc["words"])
            for w, c in hits:
                contrib = min(0.45, 0.14 * c)
                # long common words matter more than "so" / "you"
                if len(w) <= 3:
                    contrib *= 0.35
                score += contrib
                evidence.append({
                    "kind": "word", "text": w, "strength": min(1.0, c / 3),
                    "weight": round(contrib, 3),
                })

        # 3. Structural priors
        sr, mr = feat["speech_ratio"], feat["music_ratio"]
        if sid == "conversation":
            # Speech alone does not make a conversation: need turn-taking cues.
            conv_ev = max((v for l, v in ev.items() if "conversation" in l), default=0.0)
            score += 0.35 * sr * (1.0 if conv_ev > 0.1 else 0.25)
        elif sid == "speech_monologue":
            score += 0.5 * sr * (1.0 - feat["label_churn"] * 0.4)
            if transcript_words > 40:
                score += 0.2
        elif sid == "meeting":
            score += 0.15 * sr if feat["duration"] > 20 else 0.0
        elif sid == "music":
            score += 0.7 * mr
        elif sid == "singing":
            score += 0.15 * mr * sr
        elif sid == "quiet_ambience":
            score += 0.9 * feat["quiet_ratio"] + (0.4 if feat["mean_energy"] < 0.1 else 0.0)
        elif sid == "crowd":
            score += 0.15 * sr * feat["label_churn"]
        elif sid == "phone_call" and feat["duration"] > 0 and sr > 0.6:
            score += 0.06

        # Suppress scenarios that rely on speech when there is no speech
        if sid in ("conversation", "speech_monologue", "meeting", "argument",
                   "phone_call") and sr < 0.1 and not text:
            score *= 0.25

        results.append({"id": sid, "raw": score, "evidence": evidence})

    return results


def _softmax_conf(results, k=5):
    """
    Confidence = how decisively the leader beats its closest rivals (softmax
    over the top-k), damped by absolute signal strength so a "win" on almost
    no evidence still reads as low.
    """
    results.sort(key=lambda r: -r["raw"])
    top = results[0]["raw"] if results else 0.0
    signal = _clamp01(top / 1.5)
    pool = results[:k]
    exps = [math.exp(r["raw"] - top) for r in pool]
    z = sum(exps) or 1.0
    for r in results:
        r["share"] = 0.0
        r["confidence"] = 0.0
    for r, e in zip(pool, exps):
        r["share"] = e / z
        r["confidence"] = min(0.96, _clamp01(r["share"] * (0.3 + 0.7 * signal)))
    return signal


# ---------------------------------------------------------------------------
# Facts: people / mood / energy / pace / environment
# ---------------------------------------------------------------------------

def _people(ev, text, feat):
    labs = " ".join(ev.keys())
    wc = len(_tokens(text)) if text else 0
    sr = feat["speech_ratio"]
    if sr < 0.08 and wc < 3:
        return "No clear human voice"
    if "conversation" in labs and ev.get("conversation", 0) > 0.05:
        return "Two or more people talking"
    if "crowd" in labs or "hubbub" in labs:
        return "A group — many overlapping voices"
    if "child" in labs and ev.get("child speech, kid speaking", 0) > 0.05:
        return "At least one child's voice"
    if "male speech" in labs and "female speech" in labs:
        return "Likely a man and a woman"
    if "female speech" in labs:
        return "Likely one woman speaking"
    if "male speech" in labs:
        return "Likely one man speaking"
    if sr >= 0.35:
        return "At least one person speaking"
    return "Voices are brief or in the background"


def _mood(ev, text):
    scores = {k: 0.0 for k in MOOD_LEXICON}
    for lab, val in ev.items():
        for mood, words in MOOD_LEXICON.items():
            if any(w in lab for w in words):
                scores[mood] += val
    for tok in _tokens(text or ""):
        for mood, words in MOOD_LEXICON.items():
            if tok in words:
                scores[mood] += 0.08
    best = max(scores, key=scores.get)
    if scores[best] < 0.08:
        return "Neutral / matter-of-fact"
    return best.capitalize()


def _energy(feat):
    e, d, l = feat["mean_energy"], feat["dynamics"], feat["loud_ratio"]
    if feat["quiet_ratio"] > 0.7 or e < 0.07:
        return "Very quiet"
    if l > 0.3 or (e > 0.45 and d > 0.25):
        return "Loud and intense"
    if d > 0.22:
        return "Dynamic — bursts and lulls"
    if e > 0.3:
        return "Steady and active"
    return "Soft and even"


def _pace(feat, text):
    dur = feat["duration"] or 0
    wc = len(_tokens(text)) if text else 0
    if wc and dur:
        wpm = wc / dur * 60
        if wpm > 170:
            return f"Fast speech (~{int(wpm)} wpm)"
        if wpm > 110:
            return f"Natural pace (~{int(wpm)} wpm)"
        if wpm > 40:
            return f"Slow, spaced speech (~{int(wpm)} wpm)"
    ch = feat["label_churn"]
    if ch > 0.6:
        return "Constantly changing"
    if ch > 0.3:
        return "Evolving"
    return "Stable throughout"


def _environment(ev, primary_id):
    found = []
    for name, cues in ENVIRONMENT_CUES:
        strength = 0.0
        for lab, val in ev.items():
            if any(c in lab for c in cues):
                strength = max(strength, val)
        if strength >= 0.05:
            found.append((strength, name))
    found.sort(reverse=True)
    if found:
        return found[0][1]
    return SCENARIOS[primary_id]["setting"]


# ---------------------------------------------------------------------------
# Narrative: chapters + notable events
# ---------------------------------------------------------------------------

def _chapters(segments):
    """Merge consecutive windows that share the same dominant label."""
    if not segments:
        return []
    segs = sorted(segments, key=lambda s: s["index"])
    chapters = []
    cur = None
    for s in segs:
        if cur and cur["label"] == s["label"]:
            cur["end"] = s["end"]
            cur["scores"].append(s["score"])
        else:
            if cur:
                chapters.append(cur)
            cur = {"label": s["label"], "group": s.get("group", "sound"),
                   "start": s["start"], "end": s["end"], "scores": [s["score"]]}
    if cur:
        chapters.append(cur)

    out = []
    for c in chapters:
        out.append({
            "label": c["label"], "group": c["group"],
            "start": c["start"], "end": c["end"],
            "confidence": round(sum(c["scores"]) / len(c["scores"]), 3),
        })
    return out


def _notable(segments, overall_ev):
    """Windows whose label is rare in the clip but confident — one-off events."""
    if len(segments) < 3:
        return []
    counts = Counter(s["label"] for s in segments)
    total = len(segments)
    events = []
    for s in segments:
        if counts[s["label"]] == 1 and s["score"] >= 0.25 and total >= 4:
            events.append({
                "time": s["start"], "label": s["label"], "group": s.get("group", "sound"),
                "confidence": s["score"],
            })
    events.sort(key=lambda e: -e["confidence"])
    return events[:5]


def _transcript_snippet(text, n=18):
    toks = (text or "").strip().split()
    if not toks:
        return ""
    snippet = " ".join(toks[:n])
    return snippet + ("…" if len(toks) > n else "")


def _keywords(text, k=6):
    c = Counter(t for t in _tokens(text or "") if len(t) > 3 and t not in STOPWORDS)
    return [w for w, _ in c.most_common(k)]


# ---------------------------------------------------------------------------
# Description writer
# ---------------------------------------------------------------------------

def _list_phrase(items):
    items = [i for i in items if i]
    if not items:
        return ""
    if len(items) == 1:
        return items[0]
    return ", ".join(items[:-1]) + " and " + items[-1]


def _describe(primary, secondary, feat, ev, text, chapters, notable, environment, people, mood, duration):
    sc = SCENARIOS[primary["id"]]
    parts = []

    dur_txt = f"{duration:.0f}-second" if duration and duration >= 10 else (
        f"{duration:.1f}-second" if duration else "short")
    parts.append(f"This looks like a {dur_txt} recording of {sc['name'].lower()}. {sc['blurb']}")

    # What dominates, using the strongest non-trivial labels
    top_sounds = sorted(
        ((l, v) for l, v in ev.items() if v >= 0.05), key=lambda kv: -kv[1]
    )[:4]
    if top_sounds:
        names = [f"“{l}”" for l, _ in top_sounds]
        parts.append(f"The strongest sounds the model heard were {_list_phrase(names)}.")

    # Voices vs. the world
    sr = feat["speech_ratio"]
    if sr >= 0.75:
        parts.append("Voices run through almost the whole clip.")
    elif sr >= 0.35:
        parts.append(f"Voices are present for roughly {int(round(sr * 100))}% of it, "
                     "with the rest given to surrounding sound.")
    elif sr > 0.05:
        parts.append("Speech appears only briefly, so the scene is carried mostly by its sounds.")
    else:
        parts.append("There is essentially no speech — the scene is told entirely through sound.")

    # What the words add
    snippet = _transcript_snippet(text)
    if snippet:
        kws = _keywords(text)
        extra = f" Recurring words: {_list_phrase(kws[:4])}." if kws else ""
        parts.append(f"The words captured begin “{snippet}”.{extra}")

    # Secondary reading
    if secondary and secondary["confidence"] >= 0.12:
        parts.append(
            f"A secondary reading — {SCENARIOS[secondary['id']]['name'].lower()} — "
            "also fits some of the evidence, so the scene may be partly that too."
        )

    # How it unfolds
    if len(chapters) >= 2:
        first, last = chapters[0], chapters[-1]
        parts.append(
            f"It opens with {first['label'].lower()} ({_fmt_time(first['start'])}–"
            f"{_fmt_time(first['end'])}) and closes on {last['label'].lower()}, "
            f"passing through {len(chapters) - 2} other distinct moment"
            f"{'s' if len(chapters) - 2 != 1 else ''}."
            if len(chapters) > 2 else
            f"It begins with {first['label'].lower()} and shifts to {last['label'].lower()} "
            f"around {_fmt_time(last['start'])}."
        )
    elif len(chapters) == 1:
        parts.append(f"It stays consistent throughout — {chapters[0]['label'].lower()} the whole way.")

    if notable:
        n = notable[0]
        parts.append(f"A distinct one-off, {n['label'].lower()}, stands out near {_fmt_time(n['time'])}.")

    if primary["confidence"] < 0.35:
        if secondary and secondary["confidence"] >= 0.6 * primary["confidence"]:
            parts.append("Confidence is modest because the evidence is genuinely mixed — "
                         "the readings below compete closely, so treat this as a best guess.")
        else:
            parts.append("Confidence is low: the sounds were weak or ambiguous, so treat this as a best guess.")

    parts.append(f"Setting: {environment.lower()}. People: {people.lower()}. Mood: {mood.lower()}.")
    return " ".join(parts)


def _headline(primary, feat, people):
    sc = SCENARIOS[primary["id"]]
    return sc["name"]


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

def predict_scenario(meta=None, waveform=None, overall=None, transcription=None, segments=None):
    """
    Inputs are the exact payloads the pipeline already emitted:
        meta          {"duration": ...}
        waveform      {"peaks": [...]}
        overall       {"labels": [{"label","score","group"}...]}
        transcription {"text": ...}
        segments      [{"index","start","end","label","score","group","alts":[...]}]
    Returns a JSON-serialisable prediction dict.
    """
    meta = meta or {}
    segments = segments or []
    overall_labels = (overall or {}).get("labels", [])
    text = (transcription or {}).get("text", "") or ""
    peaks = (waveform or {}).get("peaks", [])
    duration = meta.get("duration") or (waveform or {}).get("duration") or 0.0

    ev = _label_evidence(overall_labels, segments)
    # Transcript sound tags are strong, human-grade evidence of an audio event.
    for tag in _tag_events(text):
        ev[tag] = max(ev.get(tag, 0.0), 0.5)
    feat = _structure(segments, overall_labels, peaks, duration)

    results = _score_scenarios(ev, text, feat)
    signal = _softmax_conf(results)

    # Nothing meaningful → honest fallback
    if not results or results[0]["raw"] < 0.12:
        results.sort(key=lambda r: 0 if r["id"] == "quiet_ambience" else 1)
        results[0]["raw"] = max(results[0]["raw"], 0.12)
        results[0]["confidence"] = 0.2
        signal = 0.1

    primary = results[0]
    secondary = results[1] if len(results) > 1 else None

    environment = _environment(ev, primary["id"])
    people = _people(ev, text, feat)
    mood = _mood(ev, text)
    energy = _energy(feat)
    pace = _pace(feat, text)
    chapters = _chapters(segments)
    notable = _notable(segments, ev)

    conf = primary["confidence"]
    level = "high" if conf >= 0.6 else "medium" if conf >= 0.35 else "low"

    description = _describe(primary, secondary, feat, ev, text, chapters, notable,
                            environment, people, mood, duration)

    def pack(r):
        sc = SCENARIOS[r["id"]]
        ev_sorted = sorted(r["evidence"], key=lambda e: -e["weight"])[:8]
        return {
            "id": r["id"], "name": sc["name"], "kana": sc["kana"],
            "confidence": round(r["confidence"], 4),
            "evidence": ev_sorted,
        }

    candidates = [pack(r) for r in results[:5] if r["raw"] > 0.05 or r is primary]

    return {
        "headline": _headline(primary, feat, people),
        "kana": SCENARIOS[primary["id"]]["kana"],
        "confidence": round(conf, 4),
        "confidence_level": level,
        "signal_strength": round(signal, 3),
        "description": description,
        "facts": {
            "setting": environment,
            "people": people,
            "mood": mood,
            "energy": energy,
            "pace": pace,
        },
        "mix": {
            "speech": round(feat["speech_ratio"], 3),
            "music": round(feat["music_ratio"], 3),
            "sound": round(feat["sound_ratio"], 3),
        },
        "candidates": candidates,
        "chapters": chapters,
        "notable": notable,
        "keywords": _keywords(text),
    }
