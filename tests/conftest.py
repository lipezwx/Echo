"""Every test runs with its own HOME, so Echo's settings, cards and progress never touch yours."""

import os
import sys
import tempfile
from pathlib import Path

_home = tempfile.mkdtemp(prefix="echo-tests-")
os.environ.update(
    HOME=_home,
    XDG_CONFIG_HOME=f"{_home}/.config",
    XDG_DATA_HOME=f"{_home}/.local/share",
    APPDATA=f"{_home}/AppData",
    QT_QPA_PLATFORM="offscreen",
)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
