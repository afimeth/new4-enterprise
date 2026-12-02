"""Simulated devices. Each one is a real MQTT client on loopback; nothing here
touches hardware. A device:
  - sets a Last Will so the broker publishes "offline" if the process dies;
  - publishes a retained "online" status only after its command subscription is
    confirmed, so the gateway never sends into a gap;
  - remembers results per op id, so a retransmitted command is acked again with
    the recorded result and is NOT actuated twice;
  - can be told to drop the next N acks (lost-ack simulation).

Run one as its own process: python -m iotgw.devices KIND DEVICE_ID PORT NS
"""
import json
import random
import sys
import threading

import paho.mqtt.client as mqtt

from .harness import nodelay


class Device:
    kind = "base"

    def __init__(self, device_id, host, port, ns, *, drop_acks=0, drop_prob=0.0, seed=0):
        self.device_id, self.host, self.port, self.ns = device_id, host, port, ns
        self.actuations = 0
        self.handled = {}  # op_id -> (ok, result)
        self.drop_acks = drop_acks
        self.drop_prob = drop_prob
        self.dropped = 0
        self._rng = random.Random(seed)
        self._lock = threading.Lock()
        self._online = threading.Event()
        self._c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"{ns}-{device_id}")
        self._c.will_set(self._t("status"), "offline", qos=1, retain=True)
        self._c.on_connect = lambda c, *a: c.subscribe(self._t("cmd"), qos=1)
        self._c.on_subscribe = self._on_subscribe
        self._c.on_message = self._on_message

    def _t(self, leaf):
        return f"{self.ns}/dev/{self.device_id}/{leaf}"

    def _on_subscribe(self, c, *a):
        c.publish(self._t("status"), "online", qos=1, retain=True)
        self._online.set()

    def start(self):
        self._online.clear()
        self._c.connect(self.host, self.port)
        nodelay(self._c)
        self._c.loop_start()
        if not self._online.wait(10):
            raise RuntimeError(f"{self.device_id} did not come online")
        return self

    def stop(self):
        """Clean shutdown: announce offline, then disconnect."""
        self._c.publish(self._t("status"), "offline", qos=1, retain=True).wait_for_publish(5)
        self._c.disconnect()
        self._c.loop_stop()

    def _on_message(self, c, _u, msg):
        if msg.topic != self._t("cmd"):
            return
        try:
            m = json.loads(msg.payload)
            op_id, cmd, args = m["op_id"], m["cmd"], m["args"]
            if not (isinstance(op_id, str) and isinstance(cmd, str) and isinstance(args, dict)):
                raise TypeError
        except (ValueError, KeyError, TypeError):
            return  # malformed command: ignored, never actuated
        with self._lock:
            if op_id in self.handled:
                ok, result = self.handled[op_id]  # retransmission: no actuation
            else:
                try:
                    ok, result = self.handle(cmd, args)
                except (KeyError, TypeError, ValueError):
                    ok, result = False, {"error": "bad arguments"}  # never raise into paho
                self.handled[op_id] = (ok, result)
            drop = False
            if self.drop_acks > 0:
                self.drop_acks -= 1
                drop = True
            elif self.drop_prob and self._rng.random() < self.drop_prob:
                drop = True
            if drop:
                self.dropped += 1
                return
        c.publish(self._t("ack"), json.dumps({"op_id": op_id, "ok": ok, "result": result}), qos=1)

    def handle(self, cmd, args):
        raise NotImplementedError


class Relay(Device):
    kind = "relay"

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.on = False

    def handle(self, cmd, args):
        if cmd == "set":
            self.on = args["on"]
            self.actuations += 1
            return True, {"on": self.on}
        if cmd == "get":
            return True, {"on": self.on}
        return False, {"error": "unknown command"}


class Thermostat(Device):
    """Device-side bounds are wider than the gateway policy; the gateway is the
    first gate, the device the last."""
    kind = "thermostat"
    HARD_MIN, HARD_MAX = 5.0, 35.0

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.target = 20.0

    def handle(self, cmd, args):
        if cmd == "set_target":
            v = args["celsius"]
            if not (self.HARD_MIN <= v <= self.HARD_MAX):
                return False, {"error": "outside hardware bounds"}
            self.target = v
            self.actuations += 1
            return True, {"target": v}
        if cmd == "get":
            return True, {"target": self.target}
        return False, {"error": "unknown command"}


class FlakySensor(Device):
    """Read-only sensor whose acks get lost with probability drop_prob."""
    kind = "sensor"

    def __init__(self, *a, **kw):
        kw.setdefault("drop_prob", 0.3)
        super().__init__(*a, **kw)
        self.reads = 0

    def handle(self, cmd, args):
        if cmd == "read":
            self.reads += 1
            return True, {"value": round(18 + self._rng.random() * 4, 2)}
        return False, {"error": "unknown command"}


KINDS = {"relay": Relay, "thermostat": Thermostat, "sensor": FlakySensor}

if __name__ == "__main__":
    kind, dev_id, port, ns = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
    KINDS[kind](dev_id, "127.0.0.1", port, ns).start()
    print("ONLINE", flush=True)
    threading.Event().wait()
