"""Small Qt helpers shared by the widgets."""


def repolish(w):
    w.style().unpolish(w)
    w.style().polish(w)


def wipe(lay):
    """Empty a layout and delete what was in it."""
    while lay.count():
        i = lay.takeAt(0)
        if i.widget():
            i.widget().hide()
            i.widget().deleteLater()
        elif i.layout():
            wipe(i.layout())
