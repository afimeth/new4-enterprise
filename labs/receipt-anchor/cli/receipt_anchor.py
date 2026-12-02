#!/usr/bin/env python3
"""receipt-anchor CLI: check a hash-chained receipt log and anchor / verify checkpoints
of it on a LOCAL EVM chain (anvil). Python standard library only; on-chain calls go
through Foundry's `cast`.

Receipt log format (JSONL, one receipt per line), see README.md:
    {"seq": 0, "ts": "...", "op_id": "...", "action": "...",
     "payload_sha256": "<64 hex>", "prev_hash": "<64 hex>", "hash": "<64 hex>"}
    hash      = sha256(canonical JSON of the row without the "hash" key)
    canonical = json.dumps(row, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    prev_hash = hash of the previous row; GENESIS (64 zeros) for row 0
    seq       = row index, starting at 0

Safety: every chain command refuses an RPC URL that is not plain http on a loopback
address, and refuses any chain id other than 31337 (anvil's local default).
"""
from __future__ import annotations

import argparse
import hashlib
import ipaddress
import json
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

GENESIS = "0" * 64
LOCAL_CHAIN_IDS = {31337}
FIELDS = {"seq", "ts", "op_id", "action", "payload_sha256", "prev_hash", "hash"}
HERE = Path(__file__).resolve().parent.parent
ARTIFACT = HERE / "out" / "ReceiptAnchor.sol" / "ReceiptAnchor.json"


# --------------------------------------------------------------------------- log format

def canonical(obj: dict) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()


def row_hash(row: dict) -> str:
    body = {k: v for k, v in row.items() if k != "hash"}
    return hashlib.sha256(canonical(body)).hexdigest()


def make_receipt(prev_hash: str, seq: int, op_id: str, action: str, payload: dict, ts: str) -> dict:
    row = {
        "seq": seq,
        "ts": ts,
        "op_id": op_id,
        "action": action,
        "payload_sha256": hashlib.sha256(canonical(payload)).hexdigest(),
        "prev_hash": prev_hash,
    }
    row["hash"] = row_hash(row)
    return row


def build_demo_log(n: int) -> list[dict]:
    rows, prev = [], GENESIS
    for i in range(n):
        payload = {"node": "demo-node", "cmd": "uptime" if i % 3 else "disk", "attempt": 1, "i": i}
        r = make_receipt(prev, i, f"op-{i:06d}", "shell_exec", payload, f"2026-12-02T00:{i // 60:02d}:{i % 60:02d}Z")
        rows.append(r)
        prev = r["hash"]
    return rows


class LogFormatError(ValueError):
    pass


def _no_duplicate_keys(pairs: list[tuple[str, object]]) -> dict:
    # Python's json keeps the last of two equal keys, other parsers keep the first. A row with a
    # repeated key could show one value to a reader and hash another, so it is rejected.
    seen = {}
    for k, v in pairs:
        if k in seen:
            raise LogFormatError(f"duplicate key {k!r}")
        seen[k] = v
    return seen


def _reject_constant(name: str):
    raise LogFormatError(f"non-standard JSON constant {name}")


def read_log(path: Path) -> list[dict]:
    rows = []
    with path.open("r", encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line, object_pairs_hook=_no_duplicate_keys, parse_constant=_reject_constant)
            except ValueError as e:
                raise LogFormatError(f"line {n}: {e}") from None
            if not isinstance(row, dict):
                raise LogFormatError(f"line {n}: not a JSON object")
            rows.append(row)
    return rows


def write_log(path: Path, rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, sort_keys=True, separators=(",", ":")) + "\n")


@dataclass
class ChainCheck:
    ok: bool
    rows: int
    first_bad: int | None = None
    reason: str = ""


def check_chain(rows: list[dict]) -> ChainCheck:
    """Recompute the chain. Returns the first row whose shape, seq, link or hash is wrong."""
    prev = GENESIS
    for i, r in enumerate(rows):
        if set(r) != FIELDS:
            return ChainCheck(False, len(rows), i, f"fields {sorted(set(r) ^ FIELDS)} unexpected or missing")
        if type(r["seq"]) is not int or not all(isinstance(r[k], str) for k in FIELDS - {"seq"}):
            return ChainCheck(False, len(rows), i, "seq must be an integer and every other field a string")
        if r["seq"] != i:
            return ChainCheck(False, len(rows), i, f"seq {r['seq']} != {i}")
        if r["prev_hash"] != prev:
            return ChainCheck(False, len(rows), i, "prev_hash does not match the previous row's hash")
        if row_hash(r) != r["hash"]:
            return ChainCheck(False, len(rows), i, "stored hash does not match recomputed hash")
        prev = r["hash"]
    return ChainCheck(True, len(rows))


# --------------------------------------------------------------------------- chain access

class Refused(RuntimeError):
    pass


def require_local_rpc(rpc: str) -> None:
    u = urlparse(rpc)
    if u.scheme != "http" or u.username or u.password or not u.hostname:
        raise Refused(f"refusing RPC {rpc!r}: only plain http on loopback is allowed")
    host = u.hostname
    if host != "localhost":
        try:
            if not ipaddress.ip_address(host).is_loopback:
                raise Refused(f"refusing RPC host {host!r}: not loopback")
        except ValueError:
            raise Refused(f"refusing RPC host {host!r}: not loopback") from None


class Chain:
    def __init__(self, rpc: str, contract: str | None = None, check_chain_id: bool = True):
        require_local_rpc(rpc)
        self.rpc = rpc
        self.contract = contract
        self.cast = shutil.which("cast") or str(Path.home() / ".foundry" / "bin" / "cast")
        if check_chain_id:
            cid = int(self._cast("chain-id"))
            if cid not in LOCAL_CHAIN_IDS:
                raise Refused(f"refusing chain id {cid}: only local chain ids {sorted(LOCAL_CHAIN_IDS)} allowed")

    def _cast(self, cmd: str, *args: str) -> str:
        p = subprocess.run([self.cast, cmd, "--rpc-url", self.rpc, *args], capture_output=True, text=True)
        if p.returncode != 0:
            # with --json, cast reports errors (including the revert reason) on stdout
            raise RuntimeError(f"cast {cmd} failed: {(p.stderr.strip() + ' ' + p.stdout.strip()).strip()}")
        return p.stdout.strip()

    def send(self, key: str, *args: str) -> dict:
        out = self._cast("send", "--private-key", key, "--json", *args)
        rcpt = json.loads(out)
        if int(rcpt["status"], 16) != 1:
            raise RuntimeError(f"transaction reverted: {rcpt.get('transactionHash')}")
        return rcpt

    def deploy(self, key: str) -> tuple[str, int]:
        code = json.loads(ARTIFACT.read_text())["bytecode"]["object"]
        rcpt = self.send(key, "--create", code)
        return rcpt["contractAddress"], int(rcpt["gasUsed"], 16)

    def call(self, sig: str, *args: str) -> list[str]:
        return self._cast("call", self.contract, sig, *args).split("\n")

    def latest_seq(self, ns: str) -> int:
        return int(self.call("latestSeq(bytes32)(uint64)", ns)[0].split()[0])

    def checkpoint(self, ns: str, seq: int) -> tuple[str, int, int]:
        out = self.call("checkpoint(bytes32,uint64)(bytes32,uint64,uint64,uint64)", ns, str(seq))
        return out[0].lower(), int(out[1].split()[0]), int(out[2].split()[0])


def ns_id(name: str) -> str:
    """Namespace id = keccak256(utf8 name), computed by cast.

    The name is always handed to cast as hex of its UTF-8 bytes: `cast keccak 0x41` hashes the
    byte 0x41, so passing the raw name would make "A" and "0x41" the same namespace."""
    cast = shutil.which("cast") or str(Path.home() / ".foundry" / "bin" / "cast")
    data = "0x" + name.encode("utf-8").hex()
    return subprocess.run([cast, "keccak", data], capture_output=True, text=True, check=True).stdout.strip()


def key_from_env() -> str:
    k = os.environ.get("RA_PRIVATE_KEY")
    if not k:
        raise SystemExit("set RA_PRIVATE_KEY (a throwaway key funded on the local chain)")
    return k


# --------------------------------------------------------------------------- operations

def publish(chain: Chain, key: str, ns_name: str, rows: list[dict], count: int | None = None) -> dict:
    cc = check_chain(rows)
    if not cc.ok:
        raise RuntimeError(f"log is broken at row {cc.first_bad} ({cc.reason}); refusing to anchor it")
    count = len(rows) if count is None else count
    if not 1 <= count <= len(rows):
        raise RuntimeError(f"count {count} out of range 1..{len(rows)}")
    ns = ns_id(ns_name)
    seq = chain.latest_seq(ns) + 1
    head = "0x" + rows[count - 1]["hash"]
    rcpt = chain.send(key, chain.contract, "anchor(bytes32,uint64,bytes32,uint64)", ns, str(seq), head, str(count))
    return {"ns": ns_name, "seq": seq, "count": count, "head": head,
            "tx": rcpt["transactionHash"], "gas_used": int(rcpt["gasUsed"], 16)}


def verify(chain: Chain, ns_name: str, rows: list[dict]) -> dict:
    """Check the log against every on-chain checkpoint of the namespace.

    Result keys: ok, checkpoints, first_bad_row (exact row, when the local chain is broken),
    or bad_range [lo, hi] (when the log was rewritten consistently, the change lies in
    rows lo..hi, the span between the last matching and the first failing checkpoint)."""
    ns = ns_id(ns_name)
    n = chain.latest_seq(ns)
    if n == 0:
        return {"ok": False, "checkpoints": 0, "reason": "no checkpoint on chain for this namespace"}
    cc = check_chain(rows)
    prev_count = 0
    for s in range(1, n + 1):
        head, count, block = chain.checkpoint(ns, s)
        if cc.first_bad is not None and cc.first_bad < count:
            return {"ok": False, "checkpoints": n, "checkpoint": s, "first_bad_row": cc.first_bad,
                    "reason": f"row {cc.first_bad}: {cc.reason}"}
        if len(rows) < count:
            return {"ok": False, "checkpoints": n, "checkpoint": s, "first_bad_row": len(rows),
                    "reason": f"log has {len(rows)} rows, checkpoint {s} covers {count}: rows removed"}
        if "0x" + rows[count - 1]["hash"] != head:
            return {"ok": False, "checkpoints": n, "checkpoint": s, "bad_range": [prev_count, count - 1],
                    "reason": f"chain is self-consistent but head at row {count - 1} differs from "
                              f"checkpoint {s} (block {block}): log rewritten in rows {prev_count}..{count - 1}"}
        prev_count = count
    result = {"ok": True, "checkpoints": n, "covered_rows": prev_count, "rows": len(rows)}
    if cc.first_bad is not None:  # broken only after the last checkpoint
        result.update(ok=False, first_bad_row=cc.first_bad,
                      reason=f"row {cc.first_bad} (not yet anchored): {cc.reason}")
    return result


# --------------------------------------------------------------------------- CLI

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="receipt_anchor", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build-demo", help="write a synthetic receipt log")
    b.add_argument("--out", required=True, type=Path); b.add_argument("--n", type=int, default=50)
    c = sub.add_parser("check", help="recompute a log's hash chain (offline)")
    c.add_argument("log", type=Path)
    for name in ("deploy", "set-publisher", "publish", "verify"):
        p = sub.add_parser(name)
        p.add_argument("--rpc", default="http://127.0.0.1:8545")
        if name != "deploy":
            p.add_argument("--contract", required=True)
        if name in ("set-publisher", "publish", "verify"):
            p.add_argument("--ns", required=True, help="namespace name, e.g. new4/demo-node")
        if name == "set-publisher":
            p.add_argument("--publisher", required=True)
        if name in ("publish", "verify"):
            p.add_argument("--log", required=True, type=Path)
        if name == "publish":
            p.add_argument("--count", type=int)
    a = ap.parse_args(argv)

    try:
        if a.cmd == "build-demo":
            write_log(a.out, build_demo_log(a.n)); print(json.dumps({"rows": a.n, "out": str(a.out)})); return 0
        if a.cmd == "check":
            cc = check_chain(read_log(a.log)); print(json.dumps(cc.__dict__)); return 0 if cc.ok else 1
        chain = Chain(a.rpc, getattr(a, "contract", None))
        if a.cmd == "deploy":
            addr, gas = chain.deploy(key_from_env()); print(json.dumps({"contract": addr, "gas_used": gas})); return 0
        if a.cmd == "set-publisher":
            r = chain.send(key_from_env(), a.contract, "setPublisher(bytes32,address)", ns_id(a.ns), a.publisher)
            print(json.dumps({"tx": r["transactionHash"], "gas_used": int(r["gasUsed"], 16)})); return 0
        if a.cmd == "publish":
            print(json.dumps(publish(chain, key_from_env(), a.ns, read_log(a.log), a.count))); return 0
        if a.cmd == "verify":
            r = verify(chain, a.ns, read_log(a.log)); print(json.dumps(r)); return 0 if r["ok"] else 1
    except Refused as e:
        print(json.dumps({"ok": False, "refused": str(e)})); return 3
    except (RuntimeError, OSError, ValueError, subprocess.CalledProcessError) as e:
        print(json.dumps({"ok": False, "error": str(e)})); return 2
    return 2


if __name__ == "__main__":
    sys.exit(main())
