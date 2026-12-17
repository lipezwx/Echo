"""Each system's own ways: frosted glass, start at login, notifications, one copy running."""

import os, re, shutil, sys
from pathlib import Path
from PySide6.QtCore import QTimer
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QSystemTrayIcon
from echo_app.config import ROOT, cfg, log
from echo_app.ui.art import logo
from echo_app.ui.theme import RADIUS


# ---------- frosted glass ----------
def blur_behind(win, on=True):
    """Ask the OS to blur whatever is behind the window: vibrancy on macOS, acrylic on Windows.
    Returns True when the OS is doing the blur. Anywhere else (or on any failure) the window just stays tinted."""
    try:
        if sys.platform == "darwin":
            fx = getattr(win, "_fx", None)
            if fx is None:
                import objc
                from AppKit import NSVisualEffectView, NSColor, NSAppearance

                view = objc.objc_object(c_void_p=int(win.winId()))
                nsw = view.window()
                nsw.setOpaque_(False)
                nsw.setBackgroundColor_(NSColor.clearColor())
                fx = NSVisualEffectView.alloc().initWithFrame_(view.frame())
                fx.setAutoresizingMask_(18)  # follow the window size (width + height)
                fx.setBlendingMode_(0)
                fx.setMaterial_(13)
                fx.setState_(1)  # behind window, HUD material, always active
                fx.setAppearance_(NSAppearance.appearanceNamed_("NSAppearanceNameVibrantDark"))
                fx.setWantsLayer_(True)
                fx.layer().setCornerRadius_(RADIUS)
                fx.layer().setMasksToBounds_(True)
                view.superview().addSubview_positioned_relativeTo_(fx, -1, view)  # right underneath the Qt view
                win._fx = fx
            fx.setHidden_(not on)
            fx.window().invalidateShadow()
            return bool(on)
        if os.name == "nt":
            import ctypes

            class Accent(ctypes.Structure):
                _fields_ = [
                    ("State", ctypes.c_int),
                    ("Flags", ctypes.c_int),
                    ("Color", ctypes.c_uint),
                    ("Anim", ctypes.c_int),
                ]

            class Attr(ctypes.Structure):
                _fields_ = [("Id", ctypes.c_int), ("Data", ctypes.c_void_p), ("Size", ctypes.c_size_t)]

            a = Accent(4 if on else 0, 2, 0x70101010, 0)  # acrylic blur, tinted near-black (AABBGGRR)
            d = Attr(19, ctypes.cast(ctypes.byref(a), ctypes.c_void_p), ctypes.sizeof(a))
            hwnd = ctypes.c_void_p(int(win.winId()))
            ctypes.windll.user32.SetWindowCompositionAttribute.argtypes = [ctypes.c_void_p, ctypes.POINTER(Attr)]
            ctypes.windll.user32.SetWindowCompositionAttribute(hwnd, ctypes.byref(d))
            ctypes.windll.dwmapi.DwmSetWindowAttribute(
                hwnd, 33, ctypes.byref(ctypes.c_int(2)), 4
            )  # round corners on Windows 11
            return bool(on)
    except Exception:
        pass
    return False


# ---------- the daily card outside the app: start at login, notifications, one copy running ----------
DAILY = [("Off", "off"), ("Open Echo on today's card", "open"), ("Send today's card as a notification", "notify")]
AUTOSTART_WHERE = (
    "Echo adds itself to your startup apps."
    if os.name == "nt"
    else "Echo adds a login item for you." if sys.platform == "darwin" else "Echo adds itself to ~/.config/autostart."
)
MAC_AGENT = Path.home() / "Library/LaunchAgents/io.github.lipezwx.echo.plist"
LINUX_AUTO = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "autostart/echo-app.desktop"


def launch_cmd():
    base = [sys.executable] if getattr(sys, "frozen", False) else [sys.executable, str(ROOT / "echo.py")]
    return base + ["--daily"]


def autostart(on):
    """Start Echo when you log in (with --daily), using each system's own way of doing it."""
    cmd = launch_cmd()
    if os.name == "nt":
        import winreg, subprocess

        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_SET_VALUE
        ) as k:
            if on:
                winreg.SetValueEx(k, "Echo", 0, winreg.REG_SZ, subprocess.list2cmdline(cmd))
            else:
                try:
                    winreg.DeleteValue(k, "Echo")
                except FileNotFoundError:
                    pass
    elif sys.platform == "darwin":
        import plistlib

        if on:
            MAC_AGENT.parent.mkdir(parents=True, exist_ok=True)
            MAC_AGENT.write_bytes(
                plistlib.dumps(
                    {
                        "Label": "io.github.lipezwx.echo",
                        "ProgramArguments": cmd,
                        "RunAtLoad": True,
                        "ProcessType": "Interactive",
                        "LimitLoadToSessionType": "Aqua",
                    }
                )
            )
        else:
            MAC_AGENT.unlink(missing_ok=True)
    else:
        if on:
            import shlex

            LINUX_AUTO.parent.mkdir(parents=True, exist_ok=True)
            LINUX_AUTO.write_text(
                "[Desktop Entry]\nType=Application\nName=Echo\nComment=Today's flashcard\nIcon=echo-app\n"
                f"Exec={shlex.join(cmd)}\nX-GNOME-Autostart-enabled=true\nTerminal=false\n",
                encoding="utf-8",
            )
        else:
            LINUX_AUTO.unlink(missing_ok=True)


def notify(title, body, tray=None, on_click=None):
    """A native notification: Notification Center on macOS, the tray balloon / toast on Windows, notify-send on Linux."""
    import subprocess

    try:
        if sys.platform == "darwin":
            q = lambda x: '"' + x.replace("\\", "\\\\").replace('"', '\\"') + '"'
            subprocess.Popen(["osascript", "-e", f"display notification {q(body)} with title {q(title)}"])
            return
        if tray is None and QSystemTrayIcon.isSystemTrayAvailable():  # a short-lived icon just for this message
            tray = QSystemTrayIcon(QIcon(logo(64)), QApplication.instance())
            tray.show()
            if on_click:
                tray.messageClicked.connect(on_click)
            QTimer.singleShot(60000, tray.deleteLater)
        if tray is not None and tray.supportsMessages():
            tray.showMessage(title, body, QIcon(logo(64)), 15000)
            return
        if sys.platform.startswith("linux") and shutil.which("notify-send"):
            subprocess.Popen(["notify-send", "-a", "Echo", title, body])
    except Exception as e:
        log(f"notification failed: {e}")


PIPE = "echo-app-" + re.sub(r"\W", "", os.environ.get("USER") or os.environ.get("USERNAME") or "me")


def already_running(msg):
    """If Echo is already open, hand it the message (show / daily) and say so."""
    from PySide6.QtNetwork import QLocalSocket

    k = QLocalSocket()
    k.connectToServer(PIPE)
    if not k.waitForConnected(300):
        return False
    k.write(msg.encode())
    k.flush()
    k.waitForBytesWritten(300)
    k.disconnectFromServer()
    return True


def listen(w):
    from PySide6.QtNetwork import QLocalServer

    QLocalServer.removeServer(PIPE)
    srv = QLocalServer(w)
    srv.listen(PIPE)

    def got():
        c = srv.nextPendingConnection()
        c.waitForReadyRead(300)
        m = bytes(c.readAll()).decode(errors="ignore")
        if m == "daily":
            w.notify_today() if cfg("daily", "off") == "notify" else w.bring(0)
        else:
            w.bring()

    srv.newConnection.connect(got)
    w._srv = srv
