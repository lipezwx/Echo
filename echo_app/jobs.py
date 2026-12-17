"""Running slow work (the AI, Whisper, files) off the UI thread."""

from PySide6.QtCore import QThread, Signal

JOBS = set()  # keep threads alive until they finish


class Job(QThread):
    """fn(*a) on a worker thread. steps=True also hands fn a function to report progress with (the `step` signal)."""

    ok, fail, step = Signal(object), Signal(str), Signal(object)

    def __init__(self, fn, *a, steps=False):
        super().__init__()
        self.fn, self.a, self.steps = fn, a, steps
        JOBS.add(self)
        self.finished.connect(lambda: JOBS.discard(self))

    def run(self):
        try:
            self.ok.emit(self.fn(*self.a, self.step.emit) if self.steps else self.fn(*self.a))
        except Exception as e:
            self.fail.emit(str(e) or type(e).__name__)
