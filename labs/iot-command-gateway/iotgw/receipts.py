"""Hash-chained receipt log (JSON lines).

Each row carries seq, prev (hash of the previous row) and hash = sha256 of the
canonical JSON of the row without its own hash. verify() recomputes every link.
Rows are chained, not signed: a writer who rewrites the whole file is not detected.
A cut tail (last rows deleted) also leaves a valid chain; it is only detected when
verify() is given a head (seq, hash) that was kept somewhere else.
Rows are parsed strictly: a repeated key, NaN/Infinity or a non-object line fails verify().
Reopening an existing file continues its chain (after verifying it).
"""
import os
import hashlib
import json
import threading
import time

GENESIS = "0" * 64


def canon(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()


def sha256(obj) -> str:
    return hashlib.sha256(canon(obj)).hexdigest()


class ReceiptLog:
    def __init__(self, path):
        self.path = path
        self._lock = threading.Lock()
        self._seq = 0
        self._prev = GENESIS
        if os.path.exists(path) and os.path.getsize(path) > 0:
            ok, n, err = verify(path)
            if not ok:
                raise ValueError(f"refusing to extend a broken receipt chain: {err}")
            last = read_rows(path)[-1]
            self._seq, self._prev = last["seq"], last["hash"]
        self._fh = open(path, "a", encoding="utf-8")

    def append(self, kind, **fields):
        with self._lock:
            self._seq += 1
            row = {"seq": self._seq, "ts": round(time.time(), 6), "prev": self._prev, "kind": kind, **fields}
            row["hash"] = sha256(row)
            self._fh.write(json.dumps(row, sort_keys=True) + "\n")
            self._fh.flush()
            self._prev = row["hash"]
            return row

    def head(self):
        """(seq, hash) of the last row; keep it elsewhere to detect a cut tail."""
        with self._lock:
            return self._seq, self._prev

    def close(self):
        with self._lock:
            self._fh.close()


def _no_duplicate_keys(pairs):
    # Python's json keeps the last of two equal keys, other parsers keep the first. A row
    # with a repeated key could show one value to a reader and hash another: refuse it.
    seen = {}
    for k, v in pairs:
        if k in seen:
            raise ValueError(f"duplicate key {k!r}")
        seen[k] = v
    return seen


def _reject_constant(name):
    raise ValueError(f"non-standard JSON constant {name}")


def read_rows(path):
    """Parse the log strictly. Raises ValueError on a line that is not a JSON object,
    a repeated key, or NaN/Infinity."""
    rows = []
    with open(path, encoding="utf-8") as fh:
        for n, line in enumerate(fh, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line, object_pairs_hook=_no_duplicate_keys,
                                 parse_constant=_reject_constant)
            except ValueError as e:
                raise ValueError(f"line {n}: {e}") from None
            if not isinstance(row, dict):
                raise ValueError(f"line {n}: not a JSON object")
            rows.append(row)
    return rows


def verify(path, head=None):
    """Return (ok, rows_checked, error). error names the first bad seq.
    head: optional (seq, hash) kept outside the file; the chain must reach it."""
    prev = GENESIS
    try:
        rows = read_rows(path)
    except ValueError as e:
        return False, 0, f"unreadable log: {e}"
    for i, row in enumerate(rows, start=1):
        body = {k: v for k, v in row.items() if k != "hash"}
        if row.get("seq") != i:
            return False, i - 1, f"sequence gap at row {i}"
        if row.get("prev") != prev:
            return False, i - 1, f"broken prev link at seq {i}"
        if sha256(body) != row.get("hash"):
            return False, i - 1, f"row hash mismatch at seq {i}"
        prev = row["hash"]
    if head is not None and (len(rows), prev) != tuple(head):
        return False, len(rows), f"chain ends at seq {len(rows)}, head says seq {head[0]}"
    return True, len(rows), None
