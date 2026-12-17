import datetime

import pytest

from echo_app import pro
from echo_app.config import S


@pytest.fixture(autouse=True)
def store(monkeypatch):
    monkeypatch.setattr(pro, "CHECKOUT_URL", "https://example.invalid/buy")
    monkeypatch.setattr(pro, "STORE_ID", 7)
    monkeypatch.setattr(pro, "PRODUCT_ID", 42)
    for k in ("pro_key", "pro_instance", "pro_checked", "pro_ok"):
        S.remove(k)


def fake(answers):
    calls = []

    def post(path, fields, timeout=15):
        calls.append((path, dict(fields)))
        a = answers[path]
        if isinstance(a, Exception):
            raise a
        return a

    return post, calls


GOOD = {
    "activated": True,
    "valid": True,
    "license_key": {"status": "active"},
    "instance": {"id": "inst-1"},
    "meta": {"store_id": 7, "product_id": 42},
}


def test_hidden_without_a_store(monkeypatch):
    monkeypatch.setattr(pro, "CHECKOUT_URL", "")
    assert not pro.available() and not pro.active()


def test_activate_and_validate(monkeypatch):
    post, calls = fake({"activate": GOOD, "validate": GOOD})
    monkeypatch.setattr(pro, "_post", post)
    assert pro.activate("  KEY-1 ") == (True, "")
    assert pro.active()
    assert calls[0][1]["license_key"] == "KEY-1" and "Echo" in calls[0][1]["instance_name"]
    assert pro.validate() and calls[1][1]["instance_id"] == "inst-1"


def test_key_from_another_product_is_refused(monkeypatch):
    other = dict(GOOD, meta={"store_id": 7, "product_id": 99})
    monkeypatch.setattr(pro, "_post", fake({"activate": other})[0])
    ok, why = pro.activate("KEY-2")
    assert not ok and why and not pro.active()


def test_offline_keeps_pro_for_a_while_then_not(monkeypatch):
    monkeypatch.setattr(pro, "_post", fake({"activate": GOOD, "validate": OSError("offline")})[0])
    pro.activate("KEY-3")
    assert pro.validate()  # offline, recently checked: still Pro
    S.setValue("pro_checked", (datetime.date.today() - datetime.timedelta(days=pro.GRACE_DAYS + 1)).isoformat())
    assert not pro.active() and pro.due_for_check()


def test_revoked_key_turns_pro_off(monkeypatch):
    monkeypatch.setattr(pro, "_post", fake({"activate": GOOD, "validate": {"valid": False, "meta": GOOD["meta"]}})[0])
    pro.activate("KEY-4")
    assert not pro.validate() and not pro.active()


def test_deactivate_clears(monkeypatch):
    post, calls = fake({"activate": GOOD, "deactivate": {"deactivated": True}})
    monkeypatch.setattr(pro, "_post", post)
    pro.activate("KEY-5")
    pro.deactivate()
    assert calls[-1][0] == "deactivate" and not pro.active()
