"""Trackpad and mouse gestures."""

import time
from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtWidgets import QScrollArea, QWidget


class Gestures(QObject):
    """Trackpad and mouse: swipe sideways to change tab, pinch or Ctrl+scroll to resize cards, side buttons to go back."""

    def __init__(self, win):
        super().__init__(win)
        self.win, self.acc, self.last, self.cool, self.pinch = win, 0.0, None, 0.0, 0.0

    def ours(self, obj):
        return isinstance(obj, QWidget) and obj.window() is self.win

    def eventFilter(self, obj, ev):
        t = ev.type()
        if t not in (QEvent.Wheel, QEvent.NativeGesture, QEvent.MouseButtonPress) or not self.ours(obj):
            return False
        key = (int(t), ev.timestamp())
        if key == self.last:
            return False  # the same event bubbling up to a parent
        self.last = key
        now = time.monotonic()
        if t == QEvent.MouseButtonPress:
            if ev.button() == Qt.BackButton:
                self.win.back()
                return True
            if ev.button() == Qt.ForwardButton:
                self.win.next_tab(1)
                return True
            return False
        if t == QEvent.NativeGesture:
            g = ev.gestureType()
            if g == Qt.ZoomNativeGesture and self.win.st.currentIndex() == 2:
                self.pinch += ev.value()
                if abs(self.pinch) > 0.18:
                    self.win.zoom_cards(1 if self.pinch > 0 else -1)
                    self.pinch = 0
                return True
            if g == Qt.SwipeNativeGesture and now > self.cool:
                self.cool = now + 0.5
                self.win.next_tab(1 if ev.value() < 0 else -1)
                return True
            return False
        d, px = ev.angleDelta(), ev.pixelDelta()
        if (
            ev.modifiers() & Qt.ControlModifier and self.win.st.currentIndex() == 2
        ):  # Ctrl+scroll, and pinch on Windows / Linux
            if now > self.cool and d.y():
                self.cool = now + 0.18
                self.win.zoom_cards(1 if d.y() > 0 else -1)
            return True
        dx, dy = (px.x(), px.y()) if not px.isNull() else (d.x() / 3, d.y() / 3)
        if abs(dx) <= abs(dy) * 1.6 or not dx:
            return False
        w = obj
        while w is not None:  # leave sideways-scrolling things alone
            if isinstance(w, QScrollArea) and w.horizontalScrollBar().maximum() > 0:
                return False
            w = w.parentWidget()
        if now < self.cool:
            return True
        self.acc = self.acc + dx if abs(dx) > 0 else 0
        if abs(self.acc) > 140:
            self.win.next_tab(-1 if self.acc > 0 else 1)
            self.acc = 0
            self.cool = now + 0.55
        return True
