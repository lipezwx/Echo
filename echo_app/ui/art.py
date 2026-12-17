"""Echo's ghost and icons, drawn in code so they are sharp at any size."""

import math

from PySide6.QtCore import QLineF, QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QGuiApplication,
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


_SQ = {}


def squircle(s, n=5.0, inset=0.0):
    """An iOS-style rounded square (a superellipse), s across. Made once per size."""
    key = (s, n, inset)
    if key in _SQ:
        return QPainterPath(_SQ[key])
    path, r, c = QPainterPath(), s / 2 - inset, s / 2
    for i in range(241):
        a = 2 * math.pi * i / 240
        ca, sa = math.cos(a), math.sin(a)
        pt = QPointF(c + r * math.copysign(abs(ca) ** (2 / n), ca), c + r * math.copysign(abs(sa) ** (2 / n), sa))
        path.moveTo(pt) if i == 0 else path.lineTo(pt)
    path.closeSubpath()
    _SQ[key] = path
    return QPainterPath(path)


_SOFT = {}


def soft(p, path, col, size, k=10, key=None):
    """Paint path as a blurred shape (drawn small, scaled up): soft shadows and glows.
    key: the same shape again, e.g. a button's shadow redrawn every frame, reuses the small image."""
    sm = _SOFT.get(key) if key is not None else None
    if sm is None:
        sm = QPixmap(max(2, int(size / k)), max(2, int(size / k)))
        sm.fill(Qt.transparent)
        q = QPainter(sm)
        q.setRenderHint(QPainter.Antialiasing)
        q.scale(1 / k, 1 / k)
        q.fillPath(path, col)
        q.end()
        if key is not None:
            _SOFT[key] = sm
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


INK, PAPER = QColor("#121214"), QColor("#f6f5f1")


def mascot(p, t, look=(0.0, 0.0), boo=0.0, body=True, mood=None, blink=0.0, costume=None):
    """Echo's ghost: one white body, two pie-cut pupils, one open "boo!" mouth.

    t maps the ghost's 0..1 box onto the painter. look (-1..1) moves the pupils; boo (0..1) opens the mouth wider.
    mood: None, "happy" (eyes smiling shut, a grin: your goal is done), "worried" (raised brows: your streak ends
    tonight) or "sleepy". blink (0..1) closes the eyes. costume: an outfit from progress.COSTUMES."""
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
    face = p.brush().color()
    lx, ly = max(-1, min(1, look[0])) * 34, max(-1, min(1, look[1])) * 30
    if mood == "happy":  # eyes smiling shut and a wide grin
        p.setPen(QPen(face, 38, Qt.SolidLine, Qt.RoundCap))
        p.setBrush(Qt.NoBrush)
        for ex in (372, 618):
            p.drawArc(QRectF(ex + lx * 0.5 - 62, 318 + ly * 0.5, 124, 110), 25 * 16, 130 * 16)
        p.setPen(Qt.NoPen)
        p.setBrush(face)
        g = QPainterPath()
        g.moveTo(408 + lx * 0.4, 548)
        g.cubicTo(430, 690, 570, 690, 592 + lx * 0.4, 548)
        g.quadTo(500, 590, 408 + lx * 0.4, 548)
        p.drawPath(g)
    else:
        shut = max(blink, 0.7 if mood == "sleepy" else 0.0)
        for ex, tilt in ((372, 8), (618, -4)):
            p.save()
            p.translate(ex + lx, 360 + ly)
            p.rotate(tilt)
            p.scale(1 + 0.06 * boo, (1 + 0.12 * boo) * max(0.08, 1 - shut))
            p.drawPath(pupil_path())
            p.restore()
        if mood == "worried":  # brows up in the middle
            p.setPen(QPen(face, 26, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(300 + lx, 250), QPointF(430 + lx, 214))
            p.drawLine(QPointF(560 + lx, 214), QPointF(690 + lx, 250))
            p.setPen(Qt.NoPen)
        p.save()
        p.translate(498 + lx * 0.4, 575 + ly * 0.3)
        p.rotate(-6)
        sm = 0.6 if mood in ("worried", "sleepy") else 1.0
        p.drawEllipse(QPointF(0, 0), 58 * (1 + 0.35 * boo) * sm, 74 * (1 + 0.55 * boo) * sm)
        p.restore()
    if costume and costume != "none":
        outfit(
            p,
            costume,
            INK if body or face.lightness() > 128 else PAPER,
            PAPER if body or face.lightness() > 128 else INK,
        )
    p.restore()


def outfit(p, name, ink, paper):
    """The ghost's outfit, drawn in the same thousandths as its face (x 0..1000, y 0..1100; the top of its head is
    at y 0). Hats sit above the box, so leave a little room over the ghost."""
    p.save()
    p.setPen(Qt.NoPen)
    if name == "party":
        p.translate(560, 70)
        p.rotate(14)
        cone = QPainterPath()
        cone.moveTo(-190, 0)
        cone.lineTo(190, 0)
        cone.lineTo(10, -430)
        cone.closeSubpath()
        p.fillPath(cone, ink)
        p.setClipPath(cone)
        for y in (-110, -250):
            p.fillRect(QRectF(-220, y - 26, 440, 52), paper)
        p.setClipping(False)
        p.setBrush(paper)
        p.setPen(QPen(ink, 14))
        p.drawEllipse(QPointF(10, -440), 56, 56)
    elif name == "scarf":
        band = QPainterPath()
        band.moveTo(-10, 690)
        band.cubicTo(300, 770, 700, 770, 1010, 690)
        band.lineTo(1010, 790)
        band.cubicTo(700, 870, 300, 870, -10, 790)
        band.closeSubpath()
        tail = QPainterPath()
        tail.addRoundedRect(QRectF(640, 760, 130, 300), 40, 40)
        tail = QTransform().translate(705, 790).rotate(-12).translate(-705, -790).map(tail)
        shape = band.united(tail)
        p.fillPath(shape, ink)
        p.setClipPath(shape)
        for x in range(40, 1000, 150):
            p.fillRect(QRectF(x, 640, 50, 520), paper)
        p.setClipping(False)
    elif name == "headphones":
        p.setPen(QPen(ink, 54, Qt.SolidLine, Qt.RoundCap))
        p.setBrush(Qt.NoBrush)
        p.drawArc(QRectF(-40, -150, 1080, 900), 18 * 16, 144 * 16)
        p.setPen(Qt.NoPen)
        for x in (-90, 960):
            p.setBrush(ink)
            p.drawRoundedRect(QRectF(x, 240, 130, 290), 56, 56)
            p.setBrush(paper)
            p.drawRoundedRect(QRectF(x + 34, 290, 62, 190), 30, 30)
    elif name == "cap":
        skull = QPainterPath()
        skull.addRoundedRect(QRectF(300, -10, 420, 150), 30, 30)
        p.fillPath(skull, ink)
        board = QPainterPath()
        board.moveTo(130, 10)
        board.lineTo(520, -150)
        board.lineTo(900, 10)
        board.lineTo(520, 160)
        board.closeSubpath()
        p.fillPath(board, ink)
        p.setPen(QPen(paper, 16, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPolyline([QPointF(520, 5), QPointF(830, 60), QPointF(830, 250)])
        p.setPen(Qt.NoPen)
        p.setBrush(paper)
        p.drawRoundedRect(QRectF(800, 240, 60, 90), 14, 14)
    elif name == "wizard":
        cone = QPainterPath()
        cone.moveTo(250, 90)
        cone.cubicTo(420, -150, 520, -420, 700, -600)
        cone.cubicTo(660, -380, 720, -120, 770, 90)
        cone.closeSubpath()
        p.fillPath(cone, ink)
        brim = QPainterPath()
        brim.addEllipse(QPointF(510, 92), 360, 66)
        p.fillPath(brim, ink)
        s = QPainterPath()
        cx, cy, r = 520, -150, 70
        for i in range(10):
            a = math.pi / 2 + i * math.pi / 5
            rr = r if i % 2 == 0 else r * 0.42
            pt = QPointF(cx + rr * math.cos(a), cy - rr * math.sin(a))
            s.moveTo(pt) if i == 0 else s.lineTo(pt)
        s.closeSubpath()
        p.fillPath(s, paper)
    elif name == "crown":
        c = QPainterPath()
        c.moveTo(290, 100)
        for x, y in ((290, -170), (395, -40), (500, -230), (605, -40), (710, -170), (710, 100)):
            c.lineTo(x, y)
        c.closeSubpath()
        p.fillPath(c, ink)
        p.setBrush(paper)
        for x, y, r in ((290, -170, 30), (500, -230, 34), (710, -170, 30), (400, 40, 24), (500, 40, 28), (600, 40, 24)):
            p.drawEllipse(QPointF(x, y), r, r)
    p.restore()


def flame_path(r, sway=0.0, core=False):
    """The streak flame's outline in rect r: a main tongue leaning a little right and a smaller one on the left.
    core: the dark heart inside it. sway (about -1..1) moves the tips, for a flicker."""
    w, h, x0, y0 = r.width(), r.height(), r.left(), r.top()

    def pt(x, y):
        return QPointF(x0 + x * w, y0 + y * h)

    f = QPainterPath()
    s = 0.04 * sway
    if core:
        f.moveTo(pt(0.5, 0.98))
        f.cubicTo(pt(0.33, 0.98), pt(0.27, 0.86), pt(0.31, 0.74))
        f.cubicTo(pt(0.35, 0.62), pt(0.45, 0.56 - s), pt(0.52 + s, 0.42))
        f.cubicTo(pt(0.57, 0.58), pt(0.71, 0.66), pt(0.71, 0.8))
        f.cubicTo(pt(0.71, 0.93), pt(0.62, 0.98), pt(0.5, 0.98))
        return f
    f.moveTo(pt(0.5, 1.0))
    f.cubicTo(pt(0.22, 1.0), pt(0.05, 0.82), pt(0.08, 0.62))
    f.cubicTo(pt(0.1, 0.46), pt(0.19, 0.36), pt(0.23 - s, 0.22))  # the small left tongue
    f.cubicTo(pt(0.31, 0.33), pt(0.36, 0.42), pt(0.4, 0.48))
    f.cubicTo(pt(0.42, 0.3), pt(0.48, 0.13), pt(0.6 + s * 1.5, 0.0))  # the main tip
    f.cubicTo(pt(0.67, 0.16), pt(0.92, 0.36), pt(0.94, 0.63))
    f.cubicTo(pt(0.96, 0.86), pt(0.76, 1.0), pt(0.5, 1.0))
    return f


def flame(p, r, k=0.0, lit=True):
    """The streak flame in rect r. k: time, for the flicker. Not lit: an outline, for a streak waiting for today."""
    sway = (math.sin(k * 7.3) * 0.6 + math.sin(k * 11.1) * 0.4) if lit and k else 0.0
    outer = flame_path(r, sway)
    if not lit:
        p.save()
        p.setPen(QPen(QColor(255, 255, 255, 150), max(1.2, r.width() * 0.08), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.setBrush(Qt.NoBrush)
        p.drawPath(outer)
        p.restore()
        return
    g = QLinearGradient(0, r.top(), 0, r.bottom())
    g.setColorAt(0, QColor("#ffffff"))
    g.setColorAt(0.65, QColor("#ececf0"))
    g.setColorAt(1, QColor("#a9a9b2"))
    p.fillPath(outer, g)
    p.fillPath(flame_path(r, -sway, core=True), QColor(18, 18, 20, 225))


def snowflake(p, c, r, col):
    """A streak freeze."""
    p.save()
    p.setPen(QPen(col, max(1.2, r * 0.16), Qt.SolidLine, Qt.RoundCap))
    for i in range(3):
        a = math.radians(90 + i * 60)
        d = QPointF(math.cos(a) * r, math.sin(a) * r)
        p.drawLine(c - d, c + d)
        for s in (-1, 1):
            tip = c + d * (0.6 * s)
            for side in (-1, 1):
                b = math.radians(90 + i * 60 + side * 45)
                p.drawLine(tip, tip + QPointF(math.cos(b) * r * 0.3 * s, math.sin(b) * r * 0.3 * s))
    p.restore()


_LOGO = {}


def logo(size):
    """Echo's icon: a glossy ghost mascot peeking up into a dark iOS-style squircle. Vector, so it's sharp at any size.
    Drawn once per size: the toolbar, the dock, the tray and the window all ask for it."""
    if size not in _LOGO:
        _LOGO[size] = _draw_logo(size)
    return _LOGO[size]


def _draw_logo(size):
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


def sprite(w, eye=(8, 8, 9), line=False, face=True):
    """A ghost drawn once at full screen resolution and reused: much cheaper than drawing the shape every frame.
    line: just its outline and face, for the ghosts drifting behind the pages (they never muddy text).
    face=False leaves the face off, for ghosts whose eyes move."""
    w = max(6, int(w))
    key = (w, eye, line, face)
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
            if face:
                p.setBrush(QColor(255, 255, 255))
                mascot(p, m, body=False)
        else:
            mascot(p, m)  # the same face as the icon
        p.end()
        _SPR[key] = pm
    return _SPR[key]


def big_ghost(h, dpr=1.0, face=True):
    """The big ghost behind everything, as a crisp line drawing: a fine white outline and its face, nothing grey to sit
    under text. face=False leaves the eyes off, so the window can draw them looking at your pointer."""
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
    if face:
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 255, 255, 34))
        mascot(p, t, body=False)  # its pie-cut eyes and "boo!"
    p.end()
    return pm


def big_ghost_box(h):
    """Where big_ghost(h) puts the ghost's 0..1 box inside its picture: (x, y, w, h)."""
    s_ = max(8.0, h)
    w = s_ / 1.1
    return w * 0.1, s_ * 0.05, w, s_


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


_GLYPH = {}


def glyph(name, px, col):
    """The dock's line icons, drawn in code so they're sharp at any size: today (a sun), new card (a speech bubble with a plus),
    my cards (two cards fanned like a hand), settings (sliders), mic. Drawn once per size and colour."""
    key = (name, px, str(col))
    if key not in _GLYPH:
        _GLYPH[key] = _draw_glyph(name, px, col)
    return _GLYPH[key]


def _draw_glyph(name, px, col):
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
