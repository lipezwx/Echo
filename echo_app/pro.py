"""Echo Pro: an optional upgrade, so Echo can keep going.

Everything Echo did before stays free, and so do the streak, the daily goal and the achievements. Pro adds extras for
people who use Echo every day:

- every outfit for the ghost, without waiting for its achievement
- up to 5 streak freezes instead of 2
- repairing a streak you lost in the last 3 days

Pro stays hidden until CHECKOUT_URL is set to the store's checkout link, so this code changes nothing for anyone until
the store is open (docs/BUSINESS.md says how to set it up). Licences are Lemon Squeezy license keys: checked online
when you activate, re-checked about once a week, and Echo stays Pro offline for up to 30 days after the last good check.
Only the key and an anonymous label ("Echo 3.0.0 · Windows") are sent, never your cards.
"""

import datetime
import json
import os
import platform
import urllib.error
import urllib.parse
import urllib.request

from echo_app import VERSION
from echo_app.config import S, cfg, log

# Fill these in once the product exists in Lemon Squeezy (Store → Products → the product's ID; Settings → Store ID).
# ECHO_CHECKOUT_URL in the environment turns Pro on for testing without editing the code.
CHECKOUT_URL = os.environ.get("ECHO_CHECKOUT_URL", "")
STORE_ID = int(os.environ.get("ECHO_STORE_ID", "0") or 0)
PRODUCT_ID = int(os.environ.get("ECHO_PRODUCT_ID", "0") or 0)
API = "https://api.lemonsqueezy.com/v1/licenses"
RECHECK_DAYS, GRACE_DAYS = 7, 30


def available():
    """Is there a store to buy Pro from? Without one, Echo shows no Pro anything."""
    return bool(CHECKOUT_URL)


def _days_since(iso):
    try:
        return (datetime.date.today() - datetime.date.fromisoformat(str(iso))).days
    except ValueError:
        return 10**6


def active():
    """Pro is on: a key that checked out recently enough."""
    return available() and cfg("pro_ok") == "1" and _days_since(cfg("pro_checked")) <= GRACE_DAYS


def _post(path, fields, timeout=15):
    """POST a form to the License API. Its errors come back as JSON too, so they're read, not raised."""
    req = urllib.request.Request(
        f"{API}/{path}", urllib.parse.urlencode(fields).encode(), {"Accept": "application/json"}
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        try:
            return json.load(e)
        except ValueError:
            return {"error": f"HTTP {e.code}"}


def _ours(d):
    """The key belongs to Echo Pro, not to some other product sold with Lemon Squeezy."""
    meta = d.get("meta") or {}
    return (not STORE_ID or meta.get("store_id") == STORE_ID) and (
        not PRODUCT_ID or meta.get("product_id") == PRODUCT_ID
    )


def label():
    return f"Echo {VERSION} · {platform.system() or 'computer'}"


def activate(key):
    """Turn Pro on with a license key. Returns (ok, why not). Needs the internet once."""
    key = key.strip()
    if not key:
        return False, "Paste your license key first."
    try:
        d = _post("activate", {"license_key": key, "instance_name": label()})
    except OSError as e:
        log(f"pro activate: {e}")
        return False, "Couldn't reach the store. Check your internet and try again."
    status = (d.get("license_key") or {}).get("status")
    if not d.get("activated") or not _ours(d) or status not in ("active", None):
        log(f"pro activate refused: {d.get('error') or status}")
        return False, "That key didn't work. Check it, or write to us and we'll sort it out."
    S.setValue("pro_key", key)
    S.setValue("pro_instance", (d.get("instance") or {}).get("id", ""))
    S.setValue("pro_checked", datetime.date.today().isoformat())
    S.setValue("pro_ok", "1")
    return True, ""


def validate():
    """Re-check the key (about once a week). Offline, the last good check keeps Pro on for a while."""
    key = cfg("pro_key")
    if not key:
        return False
    try:
        d = _post("validate", {"license_key": key, "instance_id": cfg("pro_instance")})
    except OSError as e:
        log(f"pro validate offline: {e}")
        return active()
    ok = bool(d.get("valid")) and _ours(d)
    S.setValue("pro_ok", "1" if ok else "0")
    if ok:
        S.setValue("pro_checked", datetime.date.today().isoformat())
    return ok


def due_for_check():
    return bool(cfg("pro_key")) and _days_since(cfg("pro_checked")) >= RECHECK_DAYS


def deactivate():
    """Free this computer's seat (to move Pro to another one) and turn Pro off here."""
    key, inst = cfg("pro_key"), cfg("pro_instance")
    if key and inst:
        try:
            _post("deactivate", {"license_key": key, "instance_id": inst})
        except OSError as e:
            log(f"pro deactivate offline: {e}")
    for k in ("pro_key", "pro_instance", "pro_checked", "pro_ok"):
        S.remove(k)
