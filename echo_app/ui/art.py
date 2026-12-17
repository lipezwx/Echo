"""Echo's ghost and icons, drawn in code so they are sharp at any size."""

import math, random
from PySide6.QtCore import QLineF, QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QGuiApplication,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QRadialGradient,
    QTransform,
)
from echo_app.ui.theme import PANEL

# ---------- ghost drawing + iOS-style app icon ----------
GP = QPainterPath()
GP.moveTo(0, 0.88)
GP.lineTo(0, 0.48)
GP.cubicTo(0, 0.14, 0.22, 0, 0.5, 0)
GP.cubicTo(0.78, 0, 1, 0.14, 1, 0.48)
GP.lineTo(1, 0.88)
for a_, b_ in (
    (1, 2 / 3),
    (2 / 3, 1 / 3),
    (1 / 3, 0),
):  # the hem: three rounded lobes hanging down, pointed notches between
    GP.cubicTo(a_, 1.02, b_, 1.02, b_, 0.88)
GP.closeSubpath()


def ghost(p, x, y, w, col, eye=None, look=0.0):
    t = QTransform()
    t.translate(x, y)
    t.scale(w, w * 1.1)
    p.fillPath(t.map(GP), col)
    if eye:
        p.setPen(Qt.NoPen)
        p.setBrush(eye)
        for ex in (0.33, 0.67):
            p.drawEllipse(QPointF(x + (ex + look) * w, y + 0.42 * w * 1.1), w * 0.06, w * 0.075)


def squircle(s, n=5.0, inset=0.0):
    path, r, c = QPainterPath(), s / 2 - inset, s / 2
    for i in range(241):
        a = 2 * math.pi * i / 240
        ca, sa = math.cos(a), math.sin(a)
        pt = QPointF(c + r * math.copysign(abs(ca) ** (2 / n), ca), c + r * math.copysign(abs(sa) ** (2 / n), sa))
        path.moveTo(pt) if i == 0 else path.lineTo(pt)
    path.closeSubpath()
    return path


def soft(p, path, col, size, k=10):
    """Paint path as a blurred shape (drawn small, scaled up): soft shadows and glows."""
    sm = QPixmap(max(2, int(size / k)), max(2, int(size / k)))
    sm.fill(Qt.transparent)
    q = QPainter(sm)
    q.setRenderHint(QPainter.Antialiasing)
    q.scale(1 / k, 1 / k)
    q.fillPath(path, col)
    q.end()
    p.save()
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    p.drawPixmap(QRectF(0, 0, size, size), sm, QRectF(sm.rect()))
    p.restore()


_PUPIL = {}


def pupil_path():
    """A pie-cut pupil (old-cartoon style), in thousandths of the ghost. Made once."""
    if not _PUPIL:
        pu = QPainterPath()
        pu.addEllipse(QPointF(0, 0), 62, 104)
        cut = QPainterPath()
        cut.moveTo(6, -18)
        for a_ in range(-82, -16, 2):
            cut.lineTo(6 + 170 * math.cos(math.radians(a_)), -18 + 170 * math.sin(math.radians(a_)))
        cut.closeSubpath()
        _PUPIL["p"] = pu.subtracted(cut)
    return _PUPIL["p"]


def mascot(p, t, look=(0.0, 0.0), boo=0.0, body=True):
    """Echo's ghost: one white body, two pie-cut pupils, one open "boo!" mouth.
    t maps the ghost's 0..1 box onto the painter. look (-1..1) moves the pupils; boo (0..1) opens the mouth wider."""
    if body:
        fill = QRadialGradient(
            t.map(QPointF(0.32, 0.2)), QLineF(t.map(QPointF(0, 0)), t.map(QPointF(1, 1))).length() * 0.85
        )
        fill.setColorAt(0, QColor("#ffffff"))
        fill.setColorAt(0.7, QColor("#f7f7f9"))
        fill.setColorAt(1, QColor("#d6d6dc"))
        p.fillPath(t.map(GP), fill)
    p.save()
    p.setTransform(t, True)
    p.scale(1 / 1000, 1 / 1100)
    p.setPen(Qt.NoPen)
    if body:
        p.setBrush(QColor("#000000"))  # without the body, the caller's brush colours the face
    lx, ly = max(-1, min(1, look[0])) * 34, max(-1, min(1, look[1])) * 30
    for ex, tilt in ((372, 8), (618, -4)):
        p.save()
        p.translate(ex + lx, 360 + ly)
        p.rotate(tilt)
        p.scale(1 + 0.06 * boo, 1 + 0.12 * boo)
        p.drawPath(pupil_path())
        p.restore()
    p.save()
    p.translate(498 + lx * 0.4, 575 + ly * 0.3)
    p.rotate(-6)
    p.drawEllipse(QPointF(0, 0), 58 * (1 + 0.35 * boo), 74 * (1 + 0.55 * boo))
    p.restore()
    p.restore()


def logo(size):
    """Echo's icon: a glossy ghost mascot peeking up into a dark iOS-style squircle. Vector, so it's sharp at any size."""
    s = size
    pm = QPixmap(s, s)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    shape = squircle(s)
    bg = QLinearGradient(0, 0, s, s)
    bg.setColorAt(0, QColor("#2e2e33"))
    bg.setColorAt(0.55, QColor("#141416"))
    bg.setColorAt(1, QColor("#050506"))
    p.fillPath(shape, bg)
    p.setClipPath(shape)
    glow = QRadialGradient(QPointF(0.3 * s, 0.18 * s), 0.7 * s)
    glow.setColorAt(0, QColor(255, 255, 255, 46))
    glow.setColorAt(1, QColor(255, 255, 255, 0))
    p.fillPath(shape, glow)
    # the mascot, leaning in from the lower right and cropped by the icon's edge
    w = 0.82 * s
    t = QTransform()
    t.translate(0.56 * s, 0.60 * s)
    t.rotate(-12)
    t.translate(-w / 2, -0.50 * w * 1.1)
    t.scale(w, w * 1.1)
    sh = QTransform()
    sh.translate(-0.04 * s, 0.03 * s)
    soft(p, sh.map(t.map(GP)), QColor(0, 0, 0, 170), s)  # soft shadow
    mascot(p, t)
    p.setClipping(False)
    p.setBrush(Qt.NoBrush)
    edge = QLinearGradient(0, 0, 0, s)
    edge.setColorAt(0, QColor(255, 255, 255, 60))
    edge.setColorAt(1, QColor(255, 255, 255, 10))
    p.setPen(QPen(QBrush(edge), max(1, s * 0.006)))
    p.drawPath(squircle(s, inset=s * 0.003))
    p.end()
    return pm


_SPR = {}


def sprite(w, eye=(8, 8, 9), line=False):
    """A ghost drawn once at full screen resolution and reused: much cheaper than drawing the shape every frame.
    line: just its outline and face, for the ghosts drifting behind the pages (they never muddy text)."""
    w = max(6, int(w))
    key = (w, eye, line)
    if key not in _SPR:
        dpr = max(1.0, QGuiApplication.primaryScreen().devicePixelRatio() if QGuiApplication.primaryScreen() else 1.0)
        pm = QPixmap(int(w * dpr) + 2, int(w * 1.1 * dpr) + 2)
        pm.setDevicePixelRatio(dpr)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        m = QTransform()
        m.translate(1, 1)
        m.scale(w - 2, (w - 2) * 1.1)
        if line:
            p.setPen(QPen(QColor(255, 255, 255), max(1.0, w / 34)))
            p.setBrush(Qt.NoBrush)
            p.drawPath(m.map(GP))
            p.setBrush(QColor(255, 255, 255))
            mascot(p, m, body=False)
        else:
            mascot(p, m)  # the same face as the icon
        p.end()
        _SPR[key] = pm
    return _SPR[key]


def big_ghost(h, dpr=1.0):
    """The big ghost behind everything, as a crisp line drawing: a fine white outline and its face, nothing grey to sit under text."""
    s_ = max(8.0, h)
    w = s_ / 1.1
    W, H = w * 1.2, s_ * 1.15
    pm = QPixmap(int(W * dpr), int(H * dpr))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    x, y = w * 0.1, s_ * 0.05
    t = QTransform()
    t.translate(x, y)
    t.scale(w, s_)
    body = t.map(GP)
    p.fillPath(body, QColor(*PANEL, 120))  # a touch darker inside, so the outline reads as a shape
    edge = QLinearGradient(0, y, 0, y + s_ * 0.9)
    edge.setColorAt(0, QColor(255, 255, 255, 70))
    edge.setColorAt(1, QColor(255, 255, 255, 14))
    p.setPen(QPen(QBrush(edge), max(1.2, w * 0.0035)))
    p.setBrush(Qt.NoBrush)
    p.drawPath(body)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(255, 255, 255, 34))
    mascot(p, t, body=False)  # its pie-cut eyes and "boo!"
    p.end()
    return pm


def dots(n=24, a=11):
    """A tile with one faint dot: a fine, even grid instead of noise."""
    pm = QPixmap(n, n)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(255, 255, 255, a))
    p.drawEllipse(QPointF(n / 2, n / 2), 0.9, 0.9)
    p.end()
    return pm


def grain(n=96, a=14):
    """A tiny tile of noise that gives the glass a little texture."""
    img, rnd = QImage(n, n, QImage.Format_ARGB32), random.Random(3)
    for y in range(n):
        for x in range(n):
            v = rnd.randint(0, 255)
            img.setPixelColor(x, y, QColor(v, v, v, rnd.randint(0, a)))
    return QPixmap.fromImage(img)


def glyph(name, px, col):
    """The dock's line icons, drawn in code so they're sharp at any size: today (a sun), new card (a speech bubble with a plus),
    my cards (two cards fanned like a hand), settings (sliders), mic."""
    dpr = 2.0
    pm = QPixmap(int(px * dpr), int(px * dpr))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(px / 24, px / 24)
    pen = QPen(QColor(col), 1.9, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)

    def hole(path):  # erase behind a shape, so overlapping outlines stay clean
        p.setCompositionMode(QPainter.CompositionMode_Clear)
        p.fillPath(path, Qt.black)
        p.setCompositionMode(QPainter.CompositionMode_SourceOver)

    if name == "today":
        p.drawEllipse(QPointF(12, 12), 4.3, 4.3)
        for k in range(8):
            a = k * math.pi / 4
            p.drawLine(
                QPointF(12 + 7.2 * math.cos(a), 12 + 7.2 * math.sin(a)),
                QPointF(12 + 9.6 * math.cos(a), 12 + 9.6 * math.sin(a)),
            )
    elif name == "new":
        b = QPainterPath()
        b.addRoundedRect(QRectF(3, 3.5, 18, 14), 5, 5)
        t = QPainterPath()
        t.moveTo(7.5, 16.5)
        t.lineTo(6, 21.5)
        t.lineTo(12.5, 17.2)
        p.drawPath(b.united(t))
        p.drawLine(QPointF(12, 7.3), QPointF(12, 13.7))
        p.drawLine(QPointF(8.8, 10.5), QPointF(15.2, 10.5))
    elif name == "cards":
        for cx, cy, ang in ((10.2, 12.6, -13), (13.8, 11.8, 9)):
            r = QPainterPath()
            r.addRoundedRect(QRectF(-5.6, -8, 11.2, 16), 2.4, 2.4)
            r = QTransform().translate(cx, cy).rotate(ang).map(r)
            hole(r)
            p.drawPath(r)
    elif name == "settings":
        for y, x in ((6.5, 15.5), (12, 8.5), (17.5, 13.5)):
            p.drawLine(QPointF(3.5, y), QPointF(20.5, y))
            k = QPainterPath()
            k.addEllipse(QPointF(x, y), 2.6, 2.6)
            hole(k)
            p.drawPath(k)
    elif name == "mic":
        p.drawRoundedRect(QRectF(9, 2.8, 6, 11), 3, 3)
        p.drawArc(QRectF(5.6, 5.6, 12.8, 12.8), 200 * 16, 140 * 16)
        p.drawLine(QPointF(12, 18.6), QPointF(12, 21.2))
        p.drawLine(QPointF(8.6, 21.2), QPointF(15.4, 21.2))
    p.end()
    return pm
