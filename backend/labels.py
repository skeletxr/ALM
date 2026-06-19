"""
Speech / Music / Sound taxonomy for AudioSet labels.

The AST model (MIT/ast-finetuned-audioset-10-10-0.4593) emits labels from
Google's AudioSet ontology (527 classes). For the frontend we only need a
coarse grouping so speech and non-speech elements can be rendered differently:

    speech  -> human voice / spoken language     (indigo in the UI)
    music   -> music, singing, instruments        (sage in the UI)
    sound   -> everything else: ambience, noise…   (clay in the UI)
"""

# Substrings checked case-insensitively against the label text.
# Order matters: speech is checked before music before everything-else.

_SPEECH_KEYWORDS = (
    "speech",
    "conversation",
    "narration",
    "monologue",
    "shout",
    "yell",
    "whisper",
    "babbling",
    "speech synthesizer",
    "male speech",
    "female speech",
    "child speech",
    "talk",
    "chatter",
)

_MUSIC_KEYWORDS = (
    "music",
    "singing",
    "song",
    "vocal music",
    "choir",
    "chant",
    "instrument",
    "guitar",
    "piano",
    "drum",
    "violin",
    "flute",
    "trumpet",
    "saxophone",
    "synthesizer",
    "melody",
    "rapping",
    "humming",
    "whistling",
    "orchestra",
    "bass",
    "keyboard (musical)",
)

GROUP_SPEECH = "speech"
GROUP_MUSIC = "music"
GROUP_SOUND = "sound"


def group_for(label: str) -> str:
    """Return 'speech', 'music', or 'sound' for an AudioSet label."""
    text = label.lower()

    for kw in _SPEECH_KEYWORDS:
        if kw in text:
            return GROUP_SPEECH

    # "speech synthesizer" contains "synthesizer" too, but speech wins above.
    for kw in _MUSIC_KEYWORDS:
        if kw in text:
            return GROUP_MUSIC

    return GROUP_SOUND


# Human-friendly metadata the frontend can use for legends / icons.
GROUP_META = {
    GROUP_SPEECH: {"label": "Voices & Speech", "kana": "声", "color": "indigo"},
    GROUP_MUSIC: {"label": "Music", "kana": "音楽", "color": "sage"},
    GROUP_SOUND: {"label": "Sounds & Ambience", "kana": "音", "color": "clay"},
}
