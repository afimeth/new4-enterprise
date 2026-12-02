"""Command gateway: every device command goes through here.

Rules enforced, in this order:
  1. operation id: the same op id with the same request returns the recorded
     result (delivered once); the same op id with a different request is refused
     (id_conflict).
  2. capability allowlist per device: unknown device or command -> rejected.
  3. argument check per command: wrong keys, wrong type or out of range -> rejected.
  4. presence: an offline device gets the command in a bounded per-device queue
     with an expiry; a full queue rejects; an expired command is receipted as
     expired and never delivered.
  5. delivery: publish, wait for the device ack, retransmit the SAME op id up to
     max_attempts times. No ack after that -> outcome_unknown (inspect, do not
     blindly retry). A late ack still resolves it and is receipted.
Every step writes a row to a hash-chained receipt log.
"""
import json
import math
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import paho.mqtt.client as mqtt

from .harness import nodelay
from .receipts import ReceiptLog, sha256

TERMINAL = {"ok", "device_error", "rejected", "expired", "outcome_unknown"}


class _Op:
    __slots__ = ("op_id", "device", "cmd", "args", "req_hash", "status", "result",
                 "done", "acked", "attempts", "expires_at", "ttl")

    def __init__(self, op_id, device, cmd, args, req_hash):
        self.op_id, self.device, self.cmd, self.args, self.req_hash = op_id, device, cmd, args, req_hash
        self.status = "new"
        self.result = None
        self.done = threading.Event()
        self.acked = threading.Event()
        self.attempts = 0
        self.expires_at = None
        self.ttl = None


def check_args(spec: dict, args: dict):
    """Return None if args match spec, else a reason string."""
    if not isinstance(args, dict):
        return "invalid_args: args must be an object"
    if set(args) != set(spec):
        return f"invalid_args: expected keys {sorted(spec)}"
    for name, rule in spec.items():
        v = args[name]
        kind = rule["type"]
        if kind == "bool":
            if not isinstance(v, bool):
                return f"invalid_args: {name} must be bool"
        elif kind == "number":
            if isinstance(v, bool) or not isinstance(v, (int, float)):
                return f"invalid_args: {name} must be a number"
            if not (rule["min"] <= v <= rule["max"]):
                return f"out_of_range: {name}={v} not in [{rule['min']}, {rule['max']}]"
        elif kind == "enum":
            if v not in rule["values"]:
                return f"invalid_args: {name} not in {rule['values']}"
        else:
            return f"invalid_spec: {name}"
    return None


class Gateway:
    def __init__(self, host, port, ns, policy, receipts_path, *, ack_timeout=0.5,
                 max_attempts=3, queue_limit=4, default_ttl=5.0, max_ttl=3600.0, workers=32):
        self.ns = ns
        self.policy = policy  # {device_id: {cmd: {arg: rule}}}
        self.receipts = ReceiptLog(receipts_path)
        self.ack_timeout = ack_timeout
        self.max_attempts = max_attempts
        self.queue_limit = queue_limit
        self.default_ttl = default_ttl
        self.max_ttl = max_ttl
        self._lock = threading.RLock()
        self._ops: dict[str, _Op] = {}
        self._online: dict[str, bool] = {}
        self._queues: dict[str, list[_Op]] = {}
        self._pool = ThreadPoolExecutor(max_workers=workers)
        self._timers: set[threading.Timer] = set()
        self._ready = threading.Event()
        self.counters = {"published": 0, "retransmits": 0}
        self._c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"gw-{ns}")
        self._c.on_connect = self._on_connect
        self._c.on_subscribe = lambda *a: self._ready.set()
        self._c.on_message = self._on_message
        self._c.connect(host, port)
        nodelay(self._c)
        self._c.loop_start()
        if not self._ready.wait(10):
            raise RuntimeError("gateway could not subscribe")

    # ---- MQTT plumbing -------------------------------------------------
    def _t(self, device, leaf):
        return f"{self.ns}/dev/{device}/{leaf}"

    def _on_connect(self, c, _u, _f, rc, _p):
        c.subscribe([(f"{self.ns}/dev/+/status", 1), (f"{self.ns}/dev/+/ack", 1)])

    def _on_message(self, _c, _u, msg):
        # This runs on paho's network thread. paho re-raises callback exceptions,
        # which stops the loop, so nothing a broker client sends may raise here.
        try:
            parts = msg.topic.split("/")
            device, leaf = parts[-2], parts[-1]
            if leaf == "status":
                state = msg.payload.decode("utf-8", errors="replace")
                if device not in self.policy:  # unknown device: do not grow _online
                    self.receipts.append("stray_status", device=device[:100])
                    return
                if state not in ("online", "offline"):
                    self.receipts.append("malformed_status", device=device)
                    return
                self._on_status(device, state)
            elif leaf == "ack":
                try:
                    ack = json.loads(msg.payload)
                    ok_valid = (isinstance(ack, dict) and isinstance(ack["op_id"], str)
                                and isinstance(ack["ok"], bool) and "result" in ack)
                except (ValueError, KeyError, TypeError):
                    ok_valid = False
                if not ok_valid:
                    self.receipts.append("malformed_ack", device=device)
                    return
                self._on_ack(device, ack)
        except Exception as exc:  # last line of defence: keep the loop alive
            try:
                self.receipts.append("handler_error", topic=str(msg.topic)[:200],
                                     error=type(exc).__name__)
            except Exception:
                pass

    def _on_status(self, device, state):
        to_flush = []
        with self._lock:
            online = state == "online"
            if self._online.get(device) == online:
                return
            self._online[device] = online
            self.receipts.append("presence", device=device, state=state)
            if online:
                to_flush, self._queues[device] = self._queues.get(device, []), []
        now = time.monotonic()
        for op in to_flush:
            with self._lock:
                if op.status != "queued":
                    continue
                if now >= op.expires_at:
                    self._finish(op, "expired", {"reason": "ttl elapsed while device offline"})
                    continue
                op.status = "dispatching"
                self.receipts.append("dequeued", op_id=op.op_id, device=device)
            self._pool.submit(self._deliver, op)

    def _on_ack(self, device, ack):
        with self._lock:
            op = self._ops.get(ack.get("op_id"))
            if op is None or op.device != device:
                self.receipts.append("stray_ack", device=device, op_id=ack.get("op_id"))
                return
            if op.attempts == 0 or op.status not in ("dispatching", "outcome_unknown"):
                # never sent, or already decided by the gateway (rejected/expired):
                # an ack here is forged or confused and must not change the result
                self.receipts.append("unexpected_ack", device=device, op_id=op.op_id,
                                     status=op.status)
                return
            if op.acked.is_set():
                # retransmission produced a second ack for an op already settled
                self.receipts.append("duplicate_ack", device=device, op_id=op.op_id)
                return
            op.acked.set()
            late = op.status == "outcome_unknown"
            self.receipts.append("ack", device=device, op_id=op.op_id, ok=ack["ok"],
                                 result_sha256=sha256(ack["result"]), late=late)
            status = "ok" if ack["ok"] else "device_error"
            self._finish(op, status, ack["result"], receipt=False)

    # ---- core ----------------------------------------------------------
    def _finish(self, op, status, result, receipt=True):
        op.status, op.result = status, result
        if receipt:
            self.receipts.append(status, op_id=op.op_id, device=op.device, cmd=op.cmd,
                                 detail=result)
        op.done.set()

    def _deliver(self, op):
        topic = self._t(op.device, "cmd")
        payload = json.dumps({"op_id": op.op_id, "cmd": op.cmd, "args": op.args})
        for attempt in range(1, self.max_attempts + 1):
            with self._lock:
                if op.acked.is_set():
                    return
                op.attempts = attempt
                self.receipts.append("sent", op_id=op.op_id, device=op.device, attempt=attempt)
                self.counters["published"] += 1
                if attempt > 1:
                    self.counters["retransmits"] += 1
            self._c.publish(topic, payload, qos=1)
            if op.acked.wait(self.ack_timeout):
                return
        with self._lock:
            if not op.acked.is_set():
                self._finish(op, "outcome_unknown",
                             {"reason": f"no ack after {self.max_attempts} attempts; inspect, do not retry"})

    def _expire_later(self, op, ttl):
        def fire():
            with self._lock:
                self._timers.discard(t)
                if op.status == "queued":
                    q = self._queues.get(op.device, [])
                    if op in q:
                        q.remove(op)
                    self._finish(op, "expired", {"reason": "ttl elapsed while device offline"})
        t = threading.Timer(ttl, fire)
        t.daemon = True
        self._timers.add(t)
        t.start()

    def _check_ttl(self, ttl):
        if isinstance(ttl, bool) or not isinstance(ttl, (int, float)):
            return "invalid_ttl: must be a number"
        if not math.isfinite(ttl) or ttl <= 0 or ttl > self.max_ttl:
            return f"invalid_ttl: must be in (0, {self.max_ttl}]"
        return None

    def submit(self, op_id, device, cmd, args, *, ttl=None, wait=True, timeout=None):
        if not isinstance(op_id, str) or not op_id:
            return {"op_id": op_id, "status": "rejected", "detail": {"reason": "invalid_op_id"}}
        try:
            req_hash = sha256({"device": device, "cmd": cmd, "args": args})
        except (TypeError, ValueError):
            req_hash = None
        with self._lock:
            known = self._ops.get(op_id)
            if known is not None:
                if known.req_hash != req_hash:
                    self.receipts.append("id_conflict", op_id=op_id, device=device, cmd=cmd)
                    return {"op_id": op_id, "status": "rejected", "detail": {"reason": "id_conflict"}}
                self.receipts.append("replay", op_id=op_id, device=device, status=known.status)
                op, replay = known, True
            else:
                op, replay = _Op(op_id, device, cmd, args, req_hash), False
                self._ops[op_id] = op
                well_formed = (req_hash is not None and isinstance(device, str)
                               and isinstance(cmd, str))
                self.receipts.append("intent", op_id=op_id,
                                     device=device if well_formed else repr(device)[:100],
                                     cmd=cmd if well_formed else repr(cmd)[:100],
                                     args_sha256=sha256(args) if well_formed else None)
                allowed = self.policy.get(device, {}) if well_formed else {}
                ttl = self.default_ttl if ttl is None else ttl
                if not well_formed:
                    self._finish(op, "rejected", {"reason": "invalid_request"})
                elif cmd not in allowed:
                    self._finish(op, "rejected", {"reason": "capability_denied"})
                else:
                    bad = check_args(allowed[cmd], args) or self._check_ttl(ttl)
                    if bad:
                        self._finish(op, "rejected", {"reason": bad})
                    elif self._online.get(device):
                        op.status = "dispatching"
                        self._pool.submit(self._deliver, op)
                    else:
                        q = self._queues.setdefault(device, [])
                        if len(q) >= self.queue_limit:
                            self._finish(op, "rejected", {"reason": "queue_full"})
                        else:
                            op.status = "queued"
                            op.expires_at = time.monotonic() + ttl
                            op.ttl = ttl
                            q.append(op)
                            self.receipts.append("queued", op_id=op_id, device=device, ttl_s=ttl,
                                                 depth=len(q))
                            self._expire_later(op, ttl)
        if wait:
            # wait on the op's own recorded TTL (a replay may pass none)
            limit = timeout if timeout is not None else (
                (op.ttl or 0) + self.max_attempts * self.ack_timeout + 2)
            op.done.wait(limit)
        with self._lock:
            out = {"op_id": op_id, "status": op.status if op.status in TERMINAL else "pending",
                   "detail": op.result, "attempts": op.attempts}
            if replay:
                out["replayed"] = True
            return out

    def is_online(self, device):
        with self._lock:
            return bool(self._online.get(device))

    def close(self):
        with self._lock:
            for t in self._timers:
                t.cancel()
            self._timers.clear()
        self._c.loop_stop()
        self._c.disconnect()
        self._pool.shutdown(wait=False, cancel_futures=True)
        self.receipts.close()
