"""Speech to text with Whisper, running on this computer."""

import os
import threading

from PySide6.QtMultimedia import QAudioFormat
from echo_app.config import DATA, HERE, cfg

# ---------- speech to text: Whisper, running locally ----------
LANGS = [("Detect automatically", ""), ("English", "en"), ("Português", "pt"), ("Español", "es")]
_model, _wlock = None, threading.Lock()


def whisper():
    """Load the bundled Whisper model once. Falls back to downloading it when run from source."""
    global _model
    with _wlock:  # the warm-up and a recording can race here
        if _model is None:
            from faster_whisper import WhisperModel

            local = HERE / "models" / "whisper-base"
            _model = WhisperModel(
                str(local) if local.exists() else "base",
                device="cpu",
                compute_type="int8",
                cpu_threads=max(1, min(8, (os.cpu_count() or 4) - 1)),  # all but one core: the window stays smooth
                download_root=str(DATA / "models"),
            )
    return _model


def transcribe(audio, hint=""):
    """audio: float32 mono numpy array at 16 kHz. hint: a few words from your decks, so Whisper spells your subject's terms right.
    No timestamps: Echo never shows them, and skipping them makes Whisper write the words faster."""
    if len(audio) < 16000 * 0.4:
        return ""
    long = len(audio) > 16000 * 30
    segs, _ = whisper().transcribe(
        audio,
        language=cfg("lang") or None,
        beam_size=3 if long else 5,  # long dictations: a narrower search, much quicker, nearly the same words
        temperature=(0.0, 0.4),  # at most one retry on a garbled stretch, instead of up to five
        condition_on_previous_text=False,  # no runaway repeats on long notes
        vad_filter=True,
        without_timestamps=True,
        initial_prompt=hint or None,
    )
    t = " ".join(s.text.strip() for s in segs).strip()
    return (
        "" if hint and len(t.split()) >= 4 and t.strip(" .").lower() in hint.lower() else t
    )  # an echo of the hint on silence isn't speech


def vocab(cards, extra=""):
    """A short glossary of your latest card titles, for Whisper."""
    seen, out = set(), []
    for c in sorted(cards, key=lambda c: -c.get("created", 0)):
        t = c.get("title", "")
        if t and t.lower() not in seen:
            seen.add(t.lower())
            out.append(t)
        if len(out) >= 12:
            break
    words = ([extra] if extra else []) + out
    return ("Glossary: " + ", ".join(words) + ".")[:240] if words else ""


def to_16k_mono(raw, fmt):
    """Convert whatever the microphone gives us into 16 kHz mono float32."""
    import numpy as np

    sf = fmt.sampleFormat()
    if sf == QAudioFormat.Int16:
        a = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
    elif sf == QAudioFormat.Int32:
        a = np.frombuffer(raw, np.int32).astype(np.float32) / 2147483648
    elif sf == QAudioFormat.Float:
        a = np.frombuffer(raw, np.float32).copy()
    else:
        a = (np.frombuffer(raw, np.uint8).astype(np.float32) - 128) / 128
    ch = max(1, fmt.channelCount())
    a = a[: len(a) // ch * ch].reshape(-1, ch).mean(axis=1)
    sr = fmt.sampleRate()
    if sr != 16000 and len(a):
        n = int(len(a) * 16000 / sr)
        a = np.interp(np.linspace(0, len(a) - 1, n), np.arange(len(a)), a).astype(np.float32)
    return a


_KIND = {
    QAudioFormat.Int16: ("<i2", 32768.0),
    QAudioFormat.Int32: ("<i4", 2147483648.0),
    QAudioFormat.Float: ("<f4", 1.0),
}


def level(raw, fmt):
    """How loud the last moment of audio is, 0..1, for the rings and the listening ghosts. Read straight from the
    microphone's samples: no conversion to 16 kHz needed just to measure loudness (it runs 12 times a second)."""
    import numpy as np

    if not raw:
        return 0.0
    dtype, full = _KIND.get(fmt.sampleFormat(), ("u1", 128.0))
    size = np.dtype(dtype).itemsize
    raw = raw[-(len(raw) // size) * size :]
    a = np.frombuffer(raw, dtype).astype(np.float32)
    if dtype == "u1":
        a -= 128.0
    return 0.0 if not len(a) else float(min(1.0, np.sqrt(np.mean(a * a)) / full * 8))
