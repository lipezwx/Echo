"""Colours, type and the style sheet."""

import re, sys

# ---------- palette: near-black greys with bright text, high contrast and easy to read ----------
BG, WHITE, MUT, TX = "#0b0b0c", "#f7f7f7", "#bdbdbd", "#ededed"
PANEL = (13, 13, 15)  # the window's own colour: near black, so white reads crisp
SURF, RAISED, WELL = "#1d1d20", "#2a2a2e", "#0e0e10"  # cards, things you point at, text boxes
LINE, LINE2 = "#3a3a3f", "#6a6a70"
SANS, SERIF = '"Inter","Segoe UI",sans-serif', '"Instrument Serif","Georgia",serif'
HAND = '"Sacramento","Segoe Script","Snell Roundhand",cursive'  # the handwriting: titles, greetings, the brand
RADIUS = 20
MOD = "⌘" if sys.platform == "darwin" else "Ctrl+"  # Qt maps Ctrl to Cmd on a Mac

# ---------- styles ----------
QSS = f"""
* {{ font-family:{SANS}; font-size:18px; color:{TX}; }}
QLabel {{ background:transparent; }}
QToolTip {{ background:{RAISED}; color:{WHITE}; border:1px solid {LINE}; padding:6px 10px; border-radius:8px; font-size:14px; }}
QScrollArea, #page {{ background:transparent; border:0; }}
#brand {{ font-family:{HAND}; font-size:34px; color:{WHITE}; }}
#hand {{ font-family:{HAND}; font-size:48px; color:{WHITE}; }}
#h1 {{ font-family:{SERIF}; font-size:42px; color:{WHITE}; }}
#h2 {{ font-family:{HAND}; font-size:48px; color:{WHITE}; }}
#h2plain {{ font-family:{SANS}; font-size:32px; font-weight:700; color:{WHITE}; }}
#over {{ color:{MUT}; font-size:15px; font-weight:600; }}
#section {{ font-family:{SANS}; color:{MUT}; font-size:14px; font-weight:700; padding:16px 0 2px 2px; }}
#kicker {{ color:{MUT}; font-size:13px; font-weight:700; }}
#num {{ font-family:{SERIF}; font-size:40px; color:{WHITE}; }}
QPushButton#sechead {{ font-family:{SANS}; color:{WHITE}; font-size:24px; font-weight:700; background:transparent; border:0; padding:0 8px 0 0; text-align:left; }}
QPushButton#sechead:hover {{ color:#ffffff; background:transparent; text-decoration:underline; }}
#label {{ color:{MUT}; font-size:15px; font-weight:600; }}
#mut {{ color:{MUT}; font-size:16px; }}
#body {{ font-size:17px; color:{WHITE}; }}
#card {{ background:{SURF}; border:1px solid rgba(255,255,255,16); border-radius:16px; }}
#flip {{ background:{SURF}; border:1px solid rgba(255,255,255,34); border-radius:20px; }}
#flip[back="true"] {{ background:{RAISED}; border-color:rgba(255,255,255,80); }}
#q {{ font-family:{SERIF}; font-size:32px; color:{WHITE}; }}
#ans {{ font-size:24px; color:{WHITE}; }}
#tile[flipping="true"], #flip[flipping="true"] {{ background:transparent; border-color:transparent; }}
#tile {{ background:{SURF}; border:1px solid rgba(255,255,255,18); border-radius:18px; }}
#tile:hover {{ background:{RAISED}; border-color:rgba(255,255,255,46); }}
#tile:focus {{ border:2px solid {WHITE}; }}
#tile[back="true"] {{ background:{RAISED}; border-color:rgba(255,255,255,46); }}
#tile[new="true"] {{ border:2px solid {WHITE}; }}
#tq {{ font-family:{SERIF}; font-size:25px; color:{WHITE}; }}
#ta {{ font-size:18px; color:{WHITE}; }}
QPushButton#open {{ padding:0; border-radius:10px; font-size:17px; background:transparent; border:1px solid transparent; color:{MUT}; }}
QPushButton#open:hover {{ color:{WHITE}; border-color:{LINE}; background:{RAISED}; }}
QPushButton#chip {{ border:1px solid {LINE}; border-radius:14px; padding:6px 16px; font-size:15px; color:{TX}; background:{SURF}; }}
QPushButton#chip:hover {{ color:{WHITE}; border-color:{LINE2}; }}
QPushButton#chip:checked {{ background:{WHITE}; color:{BG}; border-color:{WHITE}; font-weight:700; }}
QMenu {{ background:{RAISED}; border:1px solid {LINE}; border-radius:12px; padding:6px; font-size:16px; }}
QMenu::item {{ padding:9px 28px 9px 14px; border-radius:8px; }}
QMenu::item:selected {{ background:{WHITE}; color:{BG}; }}
QMenu::separator {{ height:1px; background:{LINE}; margin:5px 8px; }}
QScrollBar:horizontal {{ height:8px; background:transparent; }}
QScrollBar::handle:horizontal {{ background:{LINE2}; border-radius:4px; }}
#reply {{ background:{RAISED}; border:1px solid rgba(255,255,255,40); border-radius:16px; }}
#pill {{ color:{WHITE}; background:{LINE}; border-radius:11px; padding:3px 12px; font-size:14px; font-weight:700; }}
#toast {{ background:{WHITE}; border-radius:18px; }}
#toastt {{ color:{BG}; font-weight:700; font-size:16px; }}
QPushButton#toastb {{ background:{BG}; color:{WHITE}; border:0; border-radius:14px; padding:6px 16px; font-size:15px; font-weight:700; }}
QPushButton#toastb:hover {{ background:#333333; }}
#status {{ color:{WHITE}; font-size:17px; font-weight:500; }}
#is {{ font-size:14px; color:{MUT}; }}
#key {{ background:{RAISED}; border:1px solid {LINE2}; border-bottom-width:3px; border-radius:8px; padding:3px 10px; font-size:15px; font-weight:700; color:{WHITE}; }}
#seg {{ background:{SURF}; border:1px solid rgba(255,255,255,18); border-radius:14px; }}
QPushButton#segb {{ border:0; border-radius:10px; padding:9px 20px; color:{TX}; font-weight:500; font-size:16px; background:transparent; }}
QPushButton#segb:hover {{ color:{WHITE}; background:{RAISED}; }}
QPushButton#segb:checked {{ background:{WHITE}; color:{BG}; font-weight:700; }}
QPushButton {{ background:rgba(255,255,255,16); border:1px solid rgba(255,255,255,22); border-radius:12px; padding:11px 20px; font-weight:600; font-size:16px; }}
QPushButton:hover {{ background:rgba(255,255,255,30); border-color:rgba(255,255,255,40); }}
QPushButton:focus {{ border:2px solid {WHITE}; outline:none; }}
QPushButton#pri {{ background:{WHITE}; color:{BG}; border:2px solid {WHITE}; font-weight:700; padding:13px 30px; font-size:17px; border-radius:14px; }}
QPushButton#pri:hover {{ background:#ffffff; }}
QPushButton#pri:focus {{ border:2px solid #8a8a8a; }}
QPushButton#pri:disabled {{ background:{RAISED}; color:{MUT}; border-color:transparent; }}
QPushButton#dockb {{ background:transparent; border:0; border-radius:22px; padding:0 16px; color:{TX}; font-weight:600; font-size:15px; text-align:center; }}
QPushButton#dockb:hover {{ background:rgba(255,255,255,16); }}
QPushButton#dockb:checked, QPushButton#dockb:checked:hover {{ background:transparent; font-weight:700; }}
QPushButton#study {{ background:{WHITE}; color:{BG}; border:0; border-radius:15px; padding:8px 18px; font-size:15px; font-weight:700; }}
QPushButton#study:hover {{ background:#ffffff; }}
QDialog {{ background:{SURF}; }}
QCalendarWidget QWidget#qt_calendar_navigationbar {{ background:{RAISED}; border-radius:10px; min-height:40px; }}
QCalendarWidget QToolButton {{ color:{WHITE}; background:transparent; border:0; font-size:17px; font-weight:700; padding:4px 12px; border-radius:8px; }}
QCalendarWidget QToolButton:hover {{ background:rgba(255,255,255,22); }}
QCalendarWidget QToolButton::menu-indicator {{ image:none; width:0; }}
QCalendarWidget QSpinBox {{ background:{WELL}; color:{WHITE}; border:1px solid {LINE}; border-radius:6px; padding:2px 6px; font-size:16px; }}
QCalendarWidget QAbstractItemView {{ background:{WELL}; color:{TX}; selection-background-color:{WHITE}; selection-color:{BG}; outline:0; font-size:15px; border-radius:10px; }}
QCalendarWidget QAbstractItemView:disabled {{ color:#4a4a50; }}
QPushButton#link {{ border:0; background:transparent; color:{WHITE}; padding:8px 2px; font-size:16px; font-weight:600; text-align:left; }}
QPushButton#link:hover {{ text-decoration:underline; background:transparent; }}
QPushButton#danger {{ color:{TX}; font-size:16px; }}
QPushButton#danger:hover {{ color:{BG}; background:{WHITE}; }}
QPushButton#row {{ border:0; border-top:1px solid {LINE}; border-radius:0; text-align:left; padding:14px 4px; background:transparent; font-size:17px; font-weight:500; }}
QPushButton#row[first="true"] {{ border-top:0; }}
QPushButton#row:hover {{ color:{WHITE}; background:transparent; }}
QPushButton#row:focus {{ border:0; border-top:1px solid {LINE}; text-decoration:underline; }}
QTextEdit, QLineEdit, QComboBox {{ background:{WELL}; border:1px solid rgba(255,255,255,24); border-radius:12px; padding:11px 14px; font-size:17px; color:{WHITE};
  selection-background-color:{WHITE}; selection-color:{BG}; }}
QTextEdit:focus, QLineEdit:focus, QComboBox:focus {{ border:2px solid {WHITE}; }}
QComboBox::drop-down {{ border:0; width:32px; }}
QComboBox QAbstractItemView {{ background:{RAISED}; border:1px solid {LINE}; selection-background-color:{WHITE}; selection-color:{BG}; padding:6px; outline:0; }}
QScrollBar:vertical {{ width:10px; background:transparent; margin:2px; }}
QScrollBar::handle:vertical {{ background:{LINE2}; border-radius:4px; min-height:36px; }}
QScrollBar::handle:vertical:hover {{ background:{MUT}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height:0; }}
#hello {{ background:transparent; }}
#dot {{ color:{LINE2}; font-size:14px; }}
#dot[on="true"] {{ color:{WHITE}; }}
QPushButton#choice {{ background:{SURF}; border:2px solid {LINE}; border-radius:16px; padding:0; text-align:left; }}
QPushButton#choice:hover {{ border-color:{LINE2}; background:{RAISED}; }}
QPushButton#choice:checked {{ background:{WHITE}; border-color:{WHITE}; }}
QPushButton#choice:focus {{ border-color:{WHITE}; }}
#ct {{ font-size:19px; font-weight:700; color:{WHITE}; }}
#cs {{ font-size:15px; color:{MUT}; }}
#ct[on="true"] {{ color:{BG}; }}
#cs[on="true"] {{ color:#3a3a3f; }}
"""


def scaled(qss, k):
    """The same styles with every font size multiplied by k."""
    return qss if k == 1 else re.sub(r"font-size:(\d+)px", lambda m: f"font-size:{round(int(m[1]) * k)}px", qss)
