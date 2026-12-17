"""The microphone: listen, show a live level, then turn what you said into words."""

from PySide6.QtCore import QElapsedTimer, QObject, QTimer, Signal
from PySide6.QtMultimedia import QAudioFormat, QAudioSource, QMediaDevices
from echo_app.config import cfg
from echo_app.jobs import Job
from echo_app.speech import level, to_16k_mono, transcribe


class Recorder(QObject):
    """The microphone, for any page: start, a live level while you talk, stop, then the words (written on a worker thread)."""

    tick, stopped, heard, failed = Signal(int), Signal(), Signal(str), Signal(str)
    LIMIT = 120  # stops by itself after 2 minutes

    def __init__(self, parent):
        super().__init__(parent)
        self.buf, self.src, self.io, self.fmt, self.on, self.lv, self.hint = (
            bytearray(),
            None,
            None,
            None,
            False,
            0.0,
            "",
        )
        self.clock = QElapsedTimer()
        self.tm = QTimer(self)
        self.tm.timeout.connect(self.poll)

    @staticmethod
    def device():
        want = cfg("mic")
        devs = QMediaDevices.audioInputs()
        return next((d for d in devs if d.description() == want), QMediaDevices.defaultAudioInput())

    def start(self, hint=""):
        """Start listening. Returns why it couldn't, or "" when it's listening."""
        dev = self.device()
        if dev.isNull():
            return "No microphone found. You can type instead."
        f = QAudioFormat()
        f.setSampleRate(16000)
        f.setChannelCount(1)
        f.setSampleFormat(QAudioFormat.Int16)
        self.fmt = f if dev.isFormatSupported(f) else dev.preferredFormat()
        self.buf = bytearray()
        self.src = QAudioSource(dev, self.fmt)
        self.io = self.src.start()
        if self.io is None:
            self.src = None
            return "Couldn't open the microphone. Check it in Settings."
        self.on, self.lv, self.hint = True, 0.0, hint
        self.clock.start()
        self.tm.start(80)
        self.poll()
        return ""

    def poll(self):
        if self.io:
            self.buf.extend(self.io.readAll().data())
        self.lv = self.lv * 0.6 + level(bytes(self.buf[-12800:]), self.fmt) * 0.4
        sec = self.clock.elapsed() // 1000
        self.tick.emit(sec)
        if sec >= self.LIMIT:
            self.stop()

    def halt(self):
        self.tm.stop()
        if self.io:
            self.buf.extend(self.io.readAll().data())
        if self.src:
            self.src.stop()
        self.io = self.src = None
        self.on = False
        self.lv = 0.0

    def stop(self):
        """Stop listening and turn what was said into words in the background: heard(text), or failed(why)."""
        if not self.on:
            return
        self.halt()
        self.stopped.emit()
        try:
            audio = to_16k_mono(bytes(self.buf), self.fmt)
        except Exception as e:
            self.failed.emit(f"Couldn't read the recording ({e}).")
            return
        self.job = Job(transcribe, audio, self.hint)
        self.job.ok.connect(self.heard.emit)
        self.job.fail.connect(lambda e: self.failed.emit("Couldn't understand the audio. Try again or type it."))
        self.job.start()

    def cancel(self):
        if self.on:
            self.halt()
