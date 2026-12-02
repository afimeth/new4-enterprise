"""Small load run on loopback: gateway + simulated devices + private mosquitto.

Measures end-to-end latency of gateway.submit() (allowlist + range check +
publish + device handling + ack + receipts) and throughput. 10 % of submits
reuse an earlier op id, to check that duplicates are not actuated under load.
Writes evidence/load-run.json. This is a loopback measurement on one machine,
not a network or fleet benchmark.
"""
import json
import os
import platform
import random
import statistics
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import paho.mqtt

from iotgw.devices import KINDS
from iotgw.gateway import Gateway
from iotgw.harness import NODELAY, mosquitto_version, start_broker
from iotgw.policy import policy_for
from iotgw.receipts import read_rows, verify

TOTAL = int(os.environ.get("LOAD_TOTAL", "3000"))
CLIENTS = int(os.environ.get("LOAD_CLIENTS", "16"))
DUP_RATE = 0.10


def pct(xs, p):
    xs = sorted(xs)
    k = max(0, min(len(xs) - 1, round(p / 100 * len(xs) + 0.5) - 1))
    return xs[k]


def main():
    out_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "evidence")
    os.makedirs(out_dir, exist_ok=True)
    proc, port = start_broker()
    work = tempfile.mkdtemp(prefix="iotgw-load-")
    fleet = {f"relay{i}": "relay" for i in range(8)} | {f"thermo{i}": "thermostat" for i in range(4)}
    gw = Gateway("127.0.0.1", port, "load", policy_for(fleet), os.path.join(work, "receipts.jsonl"),
                 ack_timeout=2.0, max_attempts=3, workers=64)
    devs = [KINDS[k](d, "127.0.0.1", port, "load") for d, k in fleet.items()]
    for d in devs:
        d.start()
    while not all(gw.is_online(d.device_id) for d in devs):
        time.sleep(0.01)

    rng = random.Random(42)
    plan, issued = [], []
    for i in range(TOTAL):
        if issued and rng.random() < DUP_RATE:
            plan.append(rng.choice(issued))  # same op id, same request
            continue
        dev = rng.choice(list(fleet))
        if fleet[dev] == "relay":
            req = (f"op-{i}", dev, "set", {"on": rng.random() < 0.5})
        else:
            req = (f"op-{i}", dev, "set_target", {"celsius": round(rng.uniform(10, 28), 1)})
        plan.append(req)
        issued.append(req)

    lat, statuses, lock = [], {}, threading.Lock()

    def run(req):
        t0 = time.perf_counter()
        r = gw.submit(*req)
        dt = (time.perf_counter() - t0) * 1000
        with lock:
            lat.append(dt)
            statuses[r["status"]] = statuses.get(r["status"], 0) + 1

    t0 = time.perf_counter()
    with ThreadPoolExecutor(max_workers=CLIENTS) as ex:
        list(ex.map(run, plan))
    wall = time.perf_counter() - t0

    gw.receipts.close()
    ok, rows, err = verify(gw.receipts.path)
    kinds = {}
    for r in read_rows(gw.receipts.path):
        kinds[r["kind"]] = kinds.get(r["kind"], 0) + 1
    actuations = sum(d.actuations for d in devs)
    unique_ops = len(issued)
    result = {
        "label": "loopback measurement, one machine, simulated devices, not a fleet benchmark",
        "date_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "python": platform.python_version(),
        "paho_mqtt": paho.mqtt.__version__,
        "mosquitto": mosquitto_version(),
        "cpu_count": os.cpu_count(),
        "tcp_nodelay": NODELAY,
        "devices": len(devs),
        "client_threads": CLIENTS,
        "submits": TOTAL,
        "unique_ops": unique_ops,
        "duplicate_submits": TOTAL - unique_ops,
        "wall_s": round(wall, 3),
        "submits_per_s": round(TOTAL / wall, 1),
        "latency_ms": {"p50": round(statistics.median(lat), 3), "p95": round(pct(lat, 95), 3),
                       "p99": round(pct(lat, 99), 3), "max": round(max(lat), 3)},
        "statuses": statuses,
        "device_actuations": actuations,
        "actuations_equal_unique_ops": actuations == unique_ops,
        "retransmits": gw.counters["retransmits"],
        "receipt_rows": rows,
        "receipt_kinds": kinds,
        "receipt_chain_ok": ok,
        "receipt_chain_error": err,
    }
    for d in devs:
        d._c.loop_stop()
        d._c.disconnect()
    gw._c.loop_stop()
    gw._c.disconnect()
    proc.terminate()
    with open(os.path.join(out_dir, os.environ.get("LOAD_OUT", "load-run.json")), "w") as fh:
        json.dump(result, fh, indent=2, sort_keys=True)
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if ok and actuations == unique_ops and statuses.get("ok") == TOTAL else 1


if __name__ == "__main__":
    sys.exit(main())
