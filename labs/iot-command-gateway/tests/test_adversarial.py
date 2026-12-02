"""Adversarial review tests: each one was written to fail against the first
version of the gateway, then the code was fixed. Loopback broker only."""
import json
import math
import threading
import time

import paho.mqtt.client as mqtt

from iotgw.receipts import ReceiptLog, read_rows, verify
from test_gateway import kinds, online, wait_for


def _rogue(broker, ns):
    """An extra anonymous client on the same broker (the broker has no auth)."""
    c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"{ns}-rogue")
    c.connect("127.0.0.1", broker)
    c.loop_start()
    return c


def _pub(c, topic, payload):
    c.publish(topic, payload, qos=1).wait_for_publish(5)


# ---- forged / malformed traffic must not kill the gateway's MQTT loop --------

def test_garbage_on_status_and_ack_topics_does_not_kill_gateway(stack, broker, ns):
    gw, d = stack({"relay1": "relay"})
    online(gw, d["relay1"])
    rogue = _rogue(broker, ns)
    try:
        _pub(rogue, f"{ns}/dev/relay1/status", b"\xff\xfe")  # not UTF-8
        _pub(rogue, f"{ns}/dev/relay1/ack", json.dumps({"op_id": [1], "ok": True, "result": 1}))
        _pub(rogue, f"{ns}/dev/relay1/ack", json.dumps({"op_id": {"a": 1}, "ok": True, "result": 1}))
        time.sleep(0.3)
    finally:
        rogue.loop_stop()
        rogue.disconnect()
    r = gw.submit("op-after-garbage", "relay1", "set", {"on": True}, timeout=5)
    assert r["status"] == "ok", r
    assert d["relay1"].actuations == 1


def test_malformed_command_does_not_kill_device(stack, broker, ns):
    gw, d = stack({"relay1": "relay"})
    online(gw, d["relay1"])
    rogue = _rogue(broker, ns)
    try:
        _pub(rogue, f"{ns}/dev/relay1/cmd", json.dumps({"op_id": "x1"}))          # no cmd/args
        _pub(rogue, f"{ns}/dev/relay1/cmd", json.dumps({"op_id": ["x"], "cmd": "get", "args": {}}))
        _pub(rogue, f"{ns}/dev/relay1/cmd", json.dumps({"op_id": "x2", "cmd": "set", "args": {}}))
        time.sleep(0.3)
    finally:
        rogue.loop_stop()
        rogue.disconnect()
    r = gw.submit("op-after-badcmd", "relay1", "set", {"on": True}, timeout=5)
    assert r["status"] == "ok", r
    assert d["relay1"].actuations == 1


# ---- a forged ack must not turn a gateway decision into "ok" -----------------

def test_ack_for_rejected_or_expired_op_does_not_flip_it_to_ok(stack, broker, ns):
    gw, d = stack({"thermo1": "thermostat", "relay1": "relay"})
    online(gw, d["thermo1"])
    assert gw.submit("op-deny", "thermo1", "reboot", {})["status"] == "rejected"
    r = gw.submit("op-exp", "relay1", "set", {"on": True}, ttl=0.2)  # relay1 never online
    assert r["status"] == "expired"
    rogue = _rogue(broker, ns)
    try:
        _pub(rogue, f"{ns}/dev/thermo1/ack", json.dumps({"op_id": "op-deny", "ok": True, "result": {}}))
        _pub(rogue, f"{ns}/dev/relay1/ack", json.dumps({"op_id": "op-exp", "ok": True, "result": {}}))
        time.sleep(0.3)
    finally:
        rogue.loop_stop()
        rogue.disconnect()
    assert gw.submit("op-deny", "thermo1", "reboot", {})["status"] == "rejected"
    assert gw.submit("op-exp", "relay1", "set", {"on": True})["status"] == "expired"
    assert "ack" not in kinds(gw, "op-deny") and "ack" not in kinds(gw, "op-exp")


def test_ack_with_non_bool_ok_is_malformed(stack, broker, ns):
    """ok="false" is a truthy string; it must not be read as success."""
    gw, d = stack({"relay1": "relay"}, dev_kwargs={"relay1": {"drop_acks": 99}},
                  ack_timeout=0.1, max_attempts=1)
    online(gw, d["relay1"])
    assert gw.submit("op-s", "relay1", "set", {"on": True})["status"] == "outcome_unknown"
    rogue = _rogue(broker, ns)
    try:
        _pub(rogue, f"{ns}/dev/relay1/ack", json.dumps({"op_id": "op-s", "ok": "false", "result": {}}))
        time.sleep(0.3)
    finally:
        rogue.loop_stop()
        rogue.disconnect()
    assert gw.submit("op-s", "relay1", "set", {"on": True})["status"] == "outcome_unknown"
    assert "malformed_ack" in kinds(gw)


# ---- a malformed request must not poison its op id ---------------------------

def test_malformed_request_is_rejected_not_stuck(stack):
    gw, d = stack({"relay1": "relay"})
    online(gw, d["relay1"])
    for i, (dev, cmd, args) in enumerate([
        ("relay1", "set", ["on"]),      # list instead of dict
        ("relay1", "get", None),        # None instead of {}
        ("relay1", ["set"], {}),        # unhashable cmd
        (["relay1"], "set", {}),        # unhashable device
    ]):
        t0 = time.monotonic()
        r = gw.submit(f"op-m{i}", dev, cmd, args, timeout=3)
        assert r["status"] == "rejected", (dev, cmd, args, r)
        again = gw.submit(f"op-m{i}", dev, cmd, args, timeout=3)
        assert again["status"] == "rejected"
        assert time.monotonic() - t0 < 1.0
    assert d["relay1"].handled == {}


# ---- TTL is enforced: no infinite / negative / huge caller TTL ---------------

def test_ttl_must_be_finite_positive_and_capped(stack):
    gw, d = stack({"relay1": "relay"}, max_ttl=60)
    for i, ttl in enumerate([math.inf, math.nan, -1, 0, 10**9]):
        r = gw.submit(f"op-t{i}", "relay1", "set", {"on": True}, ttl=ttl, wait=False)
        assert r["status"] == "rejected" and r["detail"]["reason"].startswith("invalid_ttl"), (ttl, r)
    assert gw.submit("op-tok", "relay1", "set", {"on": True}, ttl=60, wait=False)["status"] == "pending"


def test_full_queue_reason_is_queue_full(stack):
    gw, d = stack({"relay1": "relay"}, queue_limit=1)
    gw.submit("q0", "relay1", "set", {"on": True}, ttl=10, wait=False)
    r = gw.submit("q1", "relay1", "set", {"on": True}, ttl=10, wait=False)
    assert r["status"] == "rejected" and r["detail"]["reason"] == "queue_full"


def test_replay_wait_uses_the_recorded_ttl(stack):
    """A replay of a queued op with no ttl argument must wait for the op's own
    expiry, not for default_ttl."""
    gw, d = stack({"relay1": "relay"}, default_ttl=0.2)
    # old wait limit: default_ttl + max_attempts * ack_timeout + 2 = 3.7 s
    gw.submit("op-long", "relay1", "set", {"on": True}, ttl=8, wait=False)
    relay = d["relay1"]
    threading.Timer(4.5, relay.start).start()
    r = gw.submit("op-long", "relay1", "set", {"on": True})
    assert r["status"] == "ok", r


# ---- receipt chain -----------------------------------------------------------

def test_reopened_receipt_log_continues_the_chain(tmp_path):
    p = str(tmp_path / "r.jsonl")
    a = ReceiptLog(p)
    a.append("x")
    a.append("y")
    a.close()
    b = ReceiptLog(p)  # gateway restart on the same file
    b.append("z")
    b.close()
    ok, n, err = verify(p)
    assert ok and n == 3, err


def test_tail_truncation_is_detected_against_a_kept_head(tmp_path):
    p = str(tmp_path / "r.jsonl")
    log = ReceiptLog(p)
    for k in "abcde":
        log.append(k)
    head = log.head()
    log.close()
    rows = read_rows(p)
    with open(p, "w") as fh:
        for r in rows[:-2]:
            fh.write(json.dumps(r, sort_keys=True) + "\n")
    assert verify(p)[0]  # without a head, a cut tail looks like a valid chain
    ok, _, err = verify(p, head=head)
    assert not ok and "head" in err


def test_duplicate_key_or_unreadable_row_fails_verify(tmp_path):
    """JSON parsers disagree on which copy of a repeated key wins. A row with "kind"
    twice could show one value to a reader and hash another, so verify() must refuse it.
    A line that is not a JSON object is reported, not raised."""
    p = str(tmp_path / "r.jsonl")
    log = ReceiptLog(p)
    log.append("rejected", op_id="op-deny")
    log.append("x")
    log.close()
    lines = open(p).read().splitlines()
    assert lines[0].count('"kind": "rejected"') == 1
    forged = lines[0].replace('"kind": "rejected"', '"kind": "ok", "kind": "rejected"')
    with open(p, "w") as fh:
        fh.write(forged + "\n" + lines[1] + "\n")
    ok, _, err = verify(p)
    assert not ok and "duplicate key" in err, err
    for junk in ("{not json", "[1, 2]", '{"seq": NaN}'):
        with open(p, "w") as fh:
            fh.write(junk + "\n")
        ok, _, err = verify(p)
        assert not ok and "unreadable" in err, (junk, err)
