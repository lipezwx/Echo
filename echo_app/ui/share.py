"""A picture of your streak to share, like Duolingo's: the ghost in its outfit, the flame, the number of days."""

import datetime
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, QStandardPaths, Qt
from PySide6.QtGui import QColor, QFont, QGuiApplication, QImage, QLinearGradient, QPainter, QRadialGradient, QTransform

from echo_app.config import DATA
from echo_app.i18n import tr
from echo_app.ui.art import flame, mascot, sprite


def streak_card(pg, size=(1080, 1350)):
    """The picture, as a QImage: portrait, the size social apps like."""
    W, H = size
    img = QImage(W, H, QImage.Format_ARGB32_Premultiplied)
    img.fill(QColor(11, 11, 12))
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.TextAntialiasing)
    glow = QRadialGradient(QPointF(W * 0.5, H * 0.36), W * 0.75)
    glow.setColorAt(0, QColor(255, 255, 255, 34))
    glow.setColorAt(1, QColor(255, 255, 255, 0))
    p.fillRect(QRectF(0, 0, W, H), glow)
    for x, y, w, a in ((0.12, 0.16, 90, 0.18), (0.82, 0.12, 70, 0.14), (0.88, 0.62, 110, 0.12), (0.08, 0.7, 60, 0.12)):
        p.setOpacity(a)  # a few ghosts drifting behind
        p.drawPixmap(QPointF(W * x - w / 2, H * y), sprite(w, line=True))
    p.setOpacity(1)
    f = QFont("Sacramento")
    f.setPixelSize(130)
    p.setFont(f)
    p.setPen(QColor(255, 255, 255))
    p.drawText(QRectF(0, 60, W, 170), Qt.AlignCenter, "Echo")
    gw = 300  # the ghost, wearing its outfit
    t = QTransform()
    t.translate(W / 2 - gw / 2 + 20, 300)
    t.rotate(-6)
    t.scale(gw, gw * 1.1)
    mascot(p, t, (0.1, 0.2), mood="happy" if pg.done_today() else None, costume=pg.costume)
    flame(p, QRectF(W / 2 - 230, 740, 130, 170), 0.0, lit=True)
    f = QFont("Instrument Serif")
    f.setPixelSize(260)
    p.setFont(f)
    p.drawText(QRectF(W / 2 - 80, 640, W / 2 + 40, 300), Qt.AlignLeft | Qt.AlignVCenter, str(pg.streak))
    f = QFont("Inter")
    f.setPixelSize(54)
    f.setWeight(QFont.Bold)
    p.setFont(f)
    p.drawText(QRectF(0, 960, W, 70), Qt.AlignCenter, tr("day streak"))
    f.setPixelSize(34)
    f.setWeight(QFont.Normal)
    p.setFont(f)
    p.setPen(QColor(200, 200, 206))
    lv = pg.level()[0]
    p.drawText(QRectF(0, 1040, W, 50), Qt.AlignCenter, tr("Level {n}", n=lv) + "  ·  " + tr("Best: {n}", n=pg.best))
    band = QLinearGradient(0, H - 150, 0, H)
    band.setColorAt(0, QColor(255, 255, 255, 0))
    band.setColorAt(1, QColor(255, 255, 255, 18))
    p.fillRect(QRectF(0, H - 150, W, 150), band)
    f.setPixelSize(30)
    p.setFont(f)
    p.setPen(QColor(170, 170, 176))
    p.drawText(
        QRectF(0, H - 120, W, 60),
        Qt.AlignCenter,
        tr("Remember what you learn, one card a day") + "  ·  github.com/lipezwx/echo",
    )
    p.end()
    return img


def save_and_copy(pg):
    """Save the picture to Pictures/Echo (or Echo's own folder) and put it on the clipboard. Returns the file."""
    img = streak_card(pg)
    pics = QStandardPaths.writableLocation(QStandardPaths.PicturesLocation)
    folder = Path(pics) / "Echo" if pics else DATA / "shared"
    try:
        folder.mkdir(parents=True, exist_ok=True)
    except OSError:
        folder = DATA
    path = folder / f"echo-streak-{datetime.date.today().isoformat()}.png"
    img.save(str(path), "PNG")
    cb = QGuiApplication.clipboard()
    if cb is not None:
        cb.setImage(img)
    return path
