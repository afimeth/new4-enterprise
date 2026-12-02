import json
import os
import signal
import subprocess
import sys
import threading
import time

from iotgw.devices import Relay
from iotgw.receipts import read_rows, sha256, verify

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def wait_for(cond, timeout=5.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if cond():
            return True
        time.sleep(0.01)
    return False


def kinds(gw, op_id=None):
    rows = read_rows(gw.receipts.path)
    return [r["kind"] for r in rows if op_id is None or r.get("op_id") == op_id]


def online(gw, *devs):
    for d in devs:
        d.start()
    assert wait_for(lambda: all(gw.is_online(d.device_id) for d in devs))


# ---- happy path -----------------------------------------------------------

def test_command_delivered_acked_and_receipted(stack):
    gw, d = stack({"relay1": "relay"})
    online(gw, d["relay1"])
    r = gw.submit("op-1", "relay1", "set", {"on": True})
    assert r["status"] == "ok" and r["detail"] == {"on": True}
    assert d["relay1"].on is True and d["relay1"].actuations == 1
    assert kinds(gw, "op-1") == ["intent", "sent", "ack"]
    assert verify(gw.receipts.path)[0]


# ---- operation ids ----------------------------------------------------------

def test_duplicate_op_id_is_delivered_once_and_returns_recorded_result(stack):
    gw, d = stack({"relay1": "relay"})
    online(gw, d["relay1"])
    first = gw.submit("op-dup", "relay1", "set", {"on": True})
    second = gw.submit("op-dup", "relay1", "set", {"on": True})
    assert first["status"] == second["status"] == "ok"
    assert second["detail"] == first["detail"] and second.get("replayed") is True
    assert d["relay1"].actuations == 1
    assert kinds(gw, "op-dup").count("sent") == 1
    assert kinds(gw, "op-dup").count("replay") == 1


def test_concurrent_duplicates_of_one_op_id_actuate_once(stack):
    gw, d = stack({"relay1": "relay"})
    online(gw, d["relay1"])
    results = []
    ts = [threading.Thread(target=lambda: results.append(
        gw.submit("op-race", "relay1", "set", {"on": True}))) for _ in range(16)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert len(results) == 16 and all(r["status"] == "ok" for r in results)
    assert d["relay1"].actuations == 1
    assert kinds(gw, "op-race").count("sent") == 1


def test_same_op_id_with_different_request_is_refused(stack):
    gw, d = stack({"relay1": "relay"})
    online(gw, d["relay1"])
    gw.submit("op-x", "relay1", "set", {"on": True})
    r = gw.submit("op-x", "relay1", "set", {"on": False})
    assert r["status"] == "rejected" and r["detail"]["reason"] == "id_conflict"
    assert d["relay1"].on is True and d["relay1"].actuations == 1
    assert "id_conflict" in kinds(gw, "op-x")


# ---- allowlist and argument checks ----------------------------------------

def test_command_outside_allowlist_is_rejected_and_receipted(stack):
    gw, d = stack({"thermo1": "thermostat"})
    online(gw, d["thermo1"])
    r = gw.submit("op-boot", "thermo1", "reboot", {})
    assert r["status"] == "rejected" and r["detail"]["reason"] == "capability_denied"
    r2 = gw.submit("op-ghost", "not-registered", "set", {"on": True})
    assert r2["status"] == "rejected" and r2["detail"]["reason"] == "capability_denied"
    assert kinds(gw, "op-boot") == ["intent", "rejected"]
    assert kinds(gw, "op-ghost") == ["intent", "rejected"]
    assert d["thermo1"].handled == {}  # the device never saw it
    # a retry of a rejected op id replays the rejection, it does not re-evaluate
    assert gw.submit("op-boot", "thermo1", "reboot", {})["status"] == "rejected"


def test_out_of_range_and_malformed_values_are_rejected(stack):
    gw, d = stack({"thermo1": "thermostat"})
    t = d["thermo1"]
    online(gw, t)
    bad = [
        ({"celsius": 40}, "out_of_range"),
        ({"celsius": 9.99}, "out_of_range"),
        ({"celsius": "hot"}, "invalid_args"),
        ({"celsius": True}, "invalid_args"),
        ({"celsius": 20, "force": True}, "invalid_args"),
        ({}, "invalid_args"),
    ]
    for i, (args, reason) in enumerate(bad):
        r = gw.submit(f"op-bad-{i}", "thermo1", "set_target", args)
        assert r["status"] == "rejected", args
        assert r["detail"]["reason"].startswith(reason), (args, r)
    assert t.actuations == 0 and t.target == 20.0
    # boundaries are inclusive
    assert gw.submit("op-lo", "thermo1", "set_target", {"celsius": 10})["status"] == "ok"
    assert gw.submit("op-hi", "thermo1", "set_target", {"celsius": 28})["status"] == "ok"
    assert t.actuations == 2 and t.target == 28


# ---- offline devices ---------------------------------------------------------

def test_offline_device_gets_queued_command_once_when_back(stack):
    gw, d = stack({"relay1": "relay"})
    relay = d["relay1"]
    online(gw, relay)
    relay.stop()
    assert wait_for(lambda: not gw.is_online("relay1"))
    r = gw.submit("op-q", "relay1", "set", {"on": True}, ttl=10, wait=False)
    assert r["status"] == "pending"
    # client retries while the device is away: no second queue entry
    r = gw.submit("op-q", "relay1", "set", {"on": True}, wait=False)
    assert r["status"] == "pending" and r["replayed"] is True
    assert kinds(gw, "op-q").count("queued") == 1
    relay.start()
    r = gw.submit("op-q", "relay1", "set", {"on": True})  # waits on the same op
    assert r["status"] == "ok"
    assert relay.actuations == 1 and relay.on is True
    k = kinds(gw, "op-q")
    assert k.index("queued") < k.index("dequeued") < k.index("sent") < k.index("ack")


def test_offline_command_expires_and_is_never_delivered(stack):
    gw, d = stack({"relay1": "relay"})
    relay = d["relay1"]
    online(gw, relay)
    relay.stop()
    assert wait_for(lambda: not gw.is_online("relay1"))
    r = gw.submit("op-exp", "relay1", "set", {"on": True}, ttl=0.3)
    assert r["status"] == "expired"
    relay.start()
    assert wait_for(lambda: gw.is_online("relay1"))
    time.sleep(0.3)
    assert relay.actuations == 0 and relay.handled == {}
    assert "sent" not in kinds(gw, "op-exp")
    assert gw.submit("op-exp", "relay1", "set", {"on": True})["status"] == "expired"


def test_offline_queue_is_bounded(stack):
    gw, d = stack({"relay1": "relay"}, queue_limit=2)
    relay = d["relay1"]
    online(gw, relay)
    relay.stop()
    assert wait_for(lambda: not gw.is_online("relay1"))
    res = [gw.submit(f"op-b{i}", "relay1", "set", {"on": bool(i % 2)}, ttl=10, wait=False)
           for i in range(3)]
    assert [r["status"] for r in res] == ["pending", "pending", "rejected"]
    assert res[2]["detail"]["reason"] == "queue_full"
    relay.start()
    assert gw.submit("op-b0", "relay1", "set", {"on": False})["status"] == "ok"
    assert gw.submit("op-b1", "relay1", "set", {"on": True})["status"] == "ok"
    assert relay.actuations == 2


def test_crashed_device_is_marked_offline_by_last_will(stack, broker, ns):
    gw, _ = stack({"relay9": "relay"})
    proc = subprocess.Popen([sys.executable, "-m", "iotgw.devices", "relay", "relay9", str(broker), ns],
                            cwd=ROOT, stdout=subprocess.PIPE, text=True)
    try:
        assert proc.stdout.readline().strip() == "ONLINE"
        assert wait_for(lambda: gw.is_online("relay9"))
        os.kill(proc.pid, signal.SIGKILL)  # no clean offline message is sent
        proc.wait(5)
        assert wait_for(lambda: not gw.is_online("relay9"))  # broker published the will
    finally:
        if proc.poll() is None:
            proc.kill()
    r = gw.submit("op-after-crash", "relay9", "set", {"on": True}, ttl=10, wait=False)
    assert r["status"] == "pending"
    replacement = Relay("relay9", "127.0.0.1", broker, ns)
    try:
        replacement.start()
        assert gw.submit("op-after-crash", "relay9", "set", {"on": True})["status"] == "ok"
        assert replacement.actuations == 1
    finally:
        replacement._c.loop_stop()
        replacement._c.disconnect()


# ---- lost acks ---------------------------------------------------------------

def test_lost_ack_is_retried_without_double_actuation(stack):
    gw, d = stack({"relay1": "relay"}, dev_kwargs={"relay1": {"drop_acks": 1}}, ack_timeout=0.3)
    relay = d["relay1"]
    online(gw, relay)
    r = gw.submit("op-lost", "relay1", "set", {"on": True})
    assert r["status"] == "ok" and r["attempts"] == 2
    assert relay.actuations == 1 and relay.dropped == 1
    k = kinds(gw, "op-lost")
    assert k.count("sent") == 2 and k.count("ack") == 1


def test_no_ack_at_all_gives_outcome_unknown_and_late_ack_resolves(stack):
    gw, d = stack({"relay1": "relay"}, dev_kwargs={"relay1": {"drop_acks": 99}},
                  ack_timeout=0.2, max_attempts=3)
    relay = d["relay1"]
    online(gw, relay)
    r = gw.submit("op-unk", "relay1", "set", {"on": True})
    assert r["status"] == "outcome_unknown"
    # the device DID actuate: this is why the gateway says unknown, not failed
    assert relay.actuations == 1 and relay.dropped == 3
    # retrying the op id does not resend; it reports the recorded unknown
    assert gw.submit("op-unk", "relay1", "set", {"on": True})["status"] == "outcome_unknown"
    assert kinds(gw, "op-unk").count("sent") == 3
    # the device later reports its recorded result; the gateway accepts it as a late ack
    ok, result = relay.handled["op-unk"]
    relay._c.publish(relay._t("ack"), json.dumps({"op_id": "op-unk", "ok": ok, "result": result}), qos=1)
    assert wait_for(lambda: gw.submit("op-unk", "relay1", "set", {"on": True})["status"] == "ok")
    late = [r for r in read_rows(gw.receipts.path) if r["kind"] == "ack" and r["op_id"] == "op-unk"]
    assert len(late) == 1 and late[0]["late"] is True
    assert relay.actuations == 1


def test_flaky_sensor_each_op_handled_once(stack):
    gw, d = stack({"sens1": "sensor"}, dev_kwargs={"sens1": {"drop_prob": 0.5, "seed": 7}},
                  ack_timeout=0.15, max_attempts=6)
    s = d["sens1"]
    online(gw, s)
    res = [gw.submit(f"op-r{i}", "sens1", "read", {}) for i in range(20)]
    assert all(r["status"] in ("ok", "outcome_unknown") for r in res)
    assert s.reads == 20  # retransmissions never caused a second read
    assert s.dropped > 0  # the flakiness actually happened
    # retransmission really happened (a resend, not a new op), and every op id
    # was handled exactly once on the device side
    assert gw.counters["retransmits"] > 0
    assert sorted(s.handled) == sorted(f"op-r{i}" for i in range(20))


# ---- receipts ----------------------------------------------------------------

def _run_some(stack):
    gw, d = stack({"relay1": "relay", "thermo1": "thermostat"})
    online(gw, d["relay1"], d["thermo1"])
    gw.submit("a", "relay1", "set", {"on": True})
    gw.submit("b", "thermo1", "set_target", {"celsius": 21.5})
    gw.submit("c", "thermo1", "reboot", {})
    gw.submit("a", "relay1", "set", {"on": True})
    return gw


def _rewrite(path, rows):
    with open(path, "w") as fh:
        for r in rows:
            fh.write(json.dumps(r, sort_keys=True) + "\n")


def test_receipt_chain_verifies(stack):
    gw = _run_some(stack)
    ok, n, err = verify(gw.receipts.path)
    assert ok and err is None and n >= 10


def test_receipt_chain_detects_edit_deletion_and_rehash(stack):
    gw = _run_some(stack)
    path = gw.receipts.path
    gw.receipts.close()
    clean = read_rows(path)

    edited = [dict(r) for r in clean]
    i = next(i for i, r in enumerate(edited) if r["kind"] == "rejected")
    edited[i]["kind"] = "ok"  # pretend the denied reboot went through
    _rewrite(path, edited)
    ok, _, err = verify(path)
    assert not ok and "row hash mismatch" in err

    _rewrite(path, clean[:3] + clean[4:])  # drop one row
    ok, _, err = verify(path)
    assert not ok and "sequence gap" in err

    rehashed = [dict(r) for r in clean]
    rehashed[i]["kind"] = "ok"
    body = {k: v for k, v in rehashed[i].items() if k != "hash"}
    rehashed[i]["hash"] = sha256(body)  # forger fixes this row's own hash
    _rewrite(path, rehashed)
    ok, _, err = verify(path)
    assert not ok and f"broken prev link at seq {i + 2}" in err

    _rewrite(path, clean)
    assert verify(path)[0]
