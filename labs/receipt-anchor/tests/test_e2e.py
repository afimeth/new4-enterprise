"""Tests for the receipt-anchor CLI.

LogFormatTest: offline checks of the JSONL hash chain.
LocalChainE2E: starts a private anvil node on a random loopback port, generates throwaway
keys at run time, deploys ReceiptAnchor, anchors a log, tampers with it and verifies.
Nothing here talks to any network other than 127.0.0.1.
"""
import copy
import hashlib
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "cli"))
import receipt_anchor as ra  # noqa: E402

FOUNDRY = Path.home() / ".foundry" / "bin"
ANVIL = shutil.which("anvil") or str(FOUNDRY / "anvil")
CAST = shutil.which("cast") or str(FOUNDRY / "cast")
GAS_OUT = ROOT / "evidence" / "e2e-gas.json"
NOT_PUBLISHER_SELECTOR = "0xf02cd7ac"  # cast sig "NotPublisher(bytes32,address)"


def rewrite_consistently(rows, idx, field, value):
    """Change one row and recompute every hash after it: a careful forger."""
    rows = copy.deepcopy(rows)
    rows[idx][field] = value
    prev = rows[idx - 1]["hash"] if idx else ra.GENESIS
    for r in rows[idx:]:
        r["prev_hash"] = prev
        r["hash"] = ra.row_hash(r)
        prev = r["hash"]
    return rows


class LogFormatTest(unittest.TestCase):
    def setUp(self):
        self.rows = ra.build_demo_log(30)

    def test_clean_log_passes(self):
        cc = ra.check_chain(self.rows)
        self.assertTrue(cc.ok)
        self.assertEqual(cc.rows, 30)

    def test_hash_is_sha256_of_canonical_row_without_hash(self):
        r = self.rows[5]
        body = {k: v for k, v in r.items() if k != "hash"}
        expect = hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        self.assertEqual(r["hash"], expect)
        self.assertEqual(self.rows[0]["prev_hash"], ra.GENESIS)

    def test_edited_payload_found_at_exact_row(self):
        rows = copy.deepcopy(self.rows)
        rows[12]["payload_sha256"] = "f" * 64
        cc = ra.check_chain(rows)
        self.assertFalse(cc.ok)
        self.assertEqual(cc.first_bad, 12)

    def test_deleted_row_found(self):
        rows = self.rows[:7] + self.rows[8:]
        cc = ra.check_chain(rows)
        self.assertEqual(cc.first_bad, 7)

    def test_swapped_rows_found(self):
        rows = copy.deepcopy(self.rows)
        rows[3], rows[4] = rows[4], rows[3]
        self.assertEqual(ra.check_chain(rows).first_bad, 3)

    def test_extra_field_found(self):
        rows = copy.deepcopy(self.rows)
        rows[2]["note"] = "x"
        self.assertEqual(ra.check_chain(rows).first_bad, 2)

    def test_consistent_rewrite_passes_offline(self):
        # The point of anchoring: an offline check cannot see a careful rewrite.
        rows = rewrite_consistently(self.rows, 9, "action", "rm_rf")
        self.assertTrue(ra.check_chain(rows).ok)
        self.assertNotEqual(rows[-1]["hash"], self.rows[-1]["hash"])

    def test_non_local_rpc_refused(self):
        for url in ("https://127.0.0.1:8545", "http://10.0.0.5:8545", "http://example.org:8545",
                    "http://user:pw@127.0.0.1:8545", "ws://127.0.0.1:8545"):
            with self.assertRaises(ra.Refused, msg=url):
                ra.require_local_rpc(url)
        for url in ("http://127.0.0.1:8545", "http://localhost:8545", "http://[::1]:8545"):
            ra.require_local_rpc(url)

    # ---- added by adversarial review (2026-12-02) ----

    def _cli(self, *args):
        return subprocess.run([sys.executable, "-I", str(ROOT / "cli" / "receipt_anchor.py"), *args],
                              capture_output=True, text=True)

    def test_duplicate_key_row_rejected(self):
        # Parser differential: a line with "action" twice. Python's json keeps the LAST value,
        # many other parsers (and a human reading the file) see the FIRST. If the verifier
        # accepted it, the file would show "rm_rf" while the hash chain checks "shell_exec".
        line = json.dumps(self.rows[3], sort_keys=True, separators=(",", ":"))
        forged = line.replace('{"action":', '{"action":"rm_rf","action":', 1)
        self.assertNotEqual(line, forged)
        with tempfile.TemporaryDirectory() as d:
            log = Path(d) / "log.jsonl"
            ra.write_log(log, self.rows)
            lines = log.read_text().splitlines()
            lines[3] = forged
            log.write_text("\n".join(lines) + "\n")
            r = self._cli("check", str(log))
            self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_non_object_or_bool_seq_rejected(self):
        rows = copy.deepcopy(self.rows)
        rows[1]["seq"] = True          # True == 1 in Python
        rows[1]["hash"] = ra.row_hash(rows[1])
        self.assertEqual(ra.check_chain(rows).first_bad, 1)

    def test_namespace_is_keccak_of_utf8_even_for_hex_looking_names(self):
        # README: namespace = keccak256(utf8 name). "A" and "0x41" are different names.
        self.assertNotEqual(ra.ns_id("A"), ra.ns_id("0x41"))
        # keccak256("new4/demo-node"), unchanged for ordinary names
        self.assertEqual(ra.ns_id("new4/demo-node"),
                         "0xd139bdbc90d6c095c658812e859a2a9238c1e08b7b66401bde4036ae9229352d")

    def test_missing_or_malformed_log_is_error_exit_2(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(self._cli("check", str(Path(d) / "nope.jsonl")).returncode, 2)
            bad = Path(d) / "bad.jsonl"
            bad.write_text("{not json\n")
            self.assertEqual(self._cli("check", str(bad)).returncode, 2)
            bad.write_text('["seq","ts","op_id","action","payload_sha256","prev_hash","hash"]\n')
            self.assertEqual(self._cli("check", str(bad)).returncode, 2)


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def new_key():
    out = subprocess.run([CAST, "wallet", "new", "--json"], capture_output=True, text=True, check=True).stdout
    d = json.loads(out)
    d = d["data"][0] if isinstance(d, dict) and "data" in d else d[0]
    return d["address"], d["private_key"]


@unittest.skipUnless(Path(ANVIL).exists() and ra.ARTIFACT.exists(), "anvil or compiled artifact missing")
class LocalChainE2E(unittest.TestCase):
    NS = "new4/demo-node"

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="receipt-anchor-"))
        port = free_port()
        cls.rpc = f"http://127.0.0.1:{port}"
        cls.anvil = subprocess.Popen([ANVIL, "--host", "127.0.0.1", "--port", str(port), "--chain-id", "31337",
                                      "--accounts", "0", "--silent"],
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(100):
            try:
                socket.create_connection(("127.0.0.1", port), timeout=0.2).close()
                break
            except OSError:
                time.sleep(0.1)
        cls.chain = ra.Chain(cls.rpc)
        # Throwaway keys generated now; funded only on this private chain.
        cls.admin, cls.admin_key = new_key()
        cls.pub, cls.pub_key = new_key()
        cls.eve, cls.eve_key = new_key()
        for addr in (cls.admin, cls.pub, cls.eve):
            subprocess.run([CAST, "rpc", "anvil_setBalance", addr, hex(10**18), "--rpc-url", cls.rpc],
                           check=True, capture_output=True)
        cls.gas = {}
        cls.contract, cls.gas["deploy"] = cls.chain.deploy(cls.admin_key)
        cls.chain.contract = cls.contract
        r = cls.chain.send(cls.admin_key, cls.contract, "setPublisher(bytes32,address)", ra.ns_id(cls.NS), cls.pub)
        cls.gas["setPublisher"] = int(r["gasUsed"], 16)

        cls.rows = ra.build_demo_log(50)
        a1 = ra.publish(cls.chain, cls.pub_key, cls.NS, cls.rows, count=20)
        a2 = ra.publish(cls.chain, cls.pub_key, cls.NS, cls.rows, count=50)
        cls.gas["anchor_first"] = a1["gas_used"]
        cls.gas["anchor_next"] = a2["gas_used"]
        cls.anchors = (a1, a2)

    @classmethod
    def tearDownClass(cls):
        cls.anvil.terminate()
        cls.anvil.wait(timeout=10)
        shutil.rmtree(cls.tmp, ignore_errors=True)
        GAS_OUT.parent.mkdir(exist_ok=True)
        GAS_OUT.write_text(json.dumps({"note": "gasUsed from transaction receipts on a local anvil node",
                                       "gas_used": cls.gas}, indent=2) + "\n")
        print("\nE2E GAS (tx receipts, local anvil):", json.dumps(cls.gas), file=sys.stderr)

    def test_anchors_landed_with_sequence_1_and_2(self):
        self.assertEqual([a["seq"] for a in self.anchors], [1, 2])
        head, count, _ = self.chain.checkpoint(ra.ns_id(self.NS), 2)
        self.assertEqual(count, 50)
        self.assertEqual(head, "0x" + self.rows[49]["hash"])

    def test_untouched_log_verifies(self):
        r = ra.verify(self.chain, self.NS, self.rows)
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["checkpoints"], 2)
        self.assertEqual(r["covered_rows"], 50)

    def test_naive_tamper_points_at_first_bad_row(self):
        rows = copy.deepcopy(self.rows)
        rows[33]["op_id"] = "op-forged"
        r = ra.verify(self.chain, self.NS, rows)
        self.assertFalse(r["ok"])
        self.assertEqual(r["first_bad_row"], 33)
        self.assertEqual(r["checkpoint"], 2)

    def test_tamper_two_rows_reports_the_earlier(self):
        rows = copy.deepcopy(self.rows)
        rows[41]["action"] = "x"
        rows[6]["action"] = "x"
        r = ra.verify(self.chain, self.NS, rows)
        self.assertEqual(r["first_bad_row"], 6)
        self.assertEqual(r["checkpoint"], 1)

    def test_consistent_rewrite_caught_and_bracketed(self):
        rows = rewrite_consistently(self.rows, 27, "action", "rm_rf")
        self.assertTrue(ra.check_chain(rows).ok)  # invisible offline
        r = ra.verify(self.chain, self.NS, rows)
        self.assertFalse(r["ok"])
        self.assertEqual(r["checkpoint"], 2)
        self.assertEqual(r["bad_range"], [20, 49])

    def test_consistent_rewrite_in_first_window(self):
        rows = rewrite_consistently(self.rows, 4, "payload_sha256", "0" * 64)
        r = ra.verify(self.chain, self.NS, rows)
        self.assertEqual((r["checkpoint"], r["bad_range"]), (1, [0, 19]))

    def test_truncated_log_caught(self):
        r = ra.verify(self.chain, self.NS, self.rows[:45])
        self.assertFalse(r["ok"])
        self.assertEqual(r["first_bad_row"], 45)

    def test_unanchored_tail_reported_separately(self):
        rows = self.rows + ra.build_demo_log(53)[50:]
        self.assertTrue(ra.verify(self.chain, self.NS, rows)["ok"])
        rows = copy.deepcopy(rows)
        rows[51]["action"] = "x"
        r = ra.verify(self.chain, self.NS, rows)
        self.assertFalse(r["ok"])
        self.assertEqual(r["first_bad_row"], 51)
        self.assertIn("not yet anchored", r["reason"])

    def test_wrong_publisher_rejected_on_chain(self):
        # count=53 > 50, so the ONLY rule that can stop this anchor is the publisher check
        # (with count=50 the count rule would also revert and the test could not tell).
        longer = ra.build_demo_log(53)
        with self.assertRaises(RuntimeError) as cm:
            ra.publish(self.chain, self.eve_key, self.NS, longer, count=53)
        self.assertIn(NOT_PUBLISHER_SELECTOR, str(cm.exception).lower())
        self.assertEqual(self.chain.latest_seq(ra.ns_id(self.NS)), 2)

    def test_broken_log_not_anchored(self):
        # A log the chain would otherwise accept (53 rows > 50), broken at row 10.
        rows = copy.deepcopy(ra.build_demo_log(53))
        rows[10]["action"] = "x"
        with self.assertRaises(RuntimeError) as cm:
            ra.publish(self.chain, self.pub_key, self.NS, rows)
        self.assertIn("refusing to anchor", str(cm.exception))
        self.assertEqual(self.chain.latest_seq(ra.ns_id(self.NS)), 2)

    def test_non_local_chain_id_refused(self):
        # A second private node on loopback that reports chain id 1 (the id a public mainnet
        # uses). It is still a local anvil with no fork; the point is that the guard looks at
        # the chain id the node reports, not only at the URL, and refuses before any call.
        port = free_port()
        rpc = f"http://127.0.0.1:{port}"
        node = subprocess.Popen([ANVIL, "--host", "127.0.0.1", "--port", str(port), "--chain-id", "1",
                                 "--accounts", "0", "--silent"],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            for _ in range(100):
                try:
                    socket.create_connection(("127.0.0.1", port), timeout=0.2).close()
                    break
                except OSError:
                    time.sleep(0.1)
            with self.assertRaises(ra.Refused):
                ra.Chain(rpc)
            log = self.tmp / "log-chainid.jsonl"
            ra.write_log(log, self.rows)
            for cmd in (["verify", "--log", str(log)], ["publish", "--log", str(log)]):
                r = subprocess.run([sys.executable, str(ROOT / "cli" / "receipt_anchor.py"), cmd[0],
                                    "--rpc", rpc, "--contract", self.contract, "--ns", self.NS, *cmd[1:]],
                                   capture_output=True, text=True,
                                   env={**os.environ, "RA_PRIVATE_KEY": self.eve_key})
                self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
                self.assertIn("chain id 1", json.loads(r.stdout)["refused"])
        finally:
            node.terminate()
            node.wait(timeout=10)

    def test_cli_end_to_end_exit_codes(self):
        log = self.tmp / "log.jsonl"
        ra.write_log(log, self.rows)
        cli = [sys.executable, str(ROOT / "cli" / "receipt_anchor.py")]
        common = ["--rpc", self.rpc, "--contract", self.contract, "--ns", self.NS, "--log", str(log)]
        ok = subprocess.run(cli + ["verify", *common], capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        tampered = copy.deepcopy(self.rows)
        tampered[17]["ts"] = "2030-01-01T00:00:00Z"
        ra.write_log(log, tampered)
        bad = subprocess.run(cli + ["verify", *common], capture_output=True, text=True)
        self.assertEqual(bad.returncode, 1)
        self.assertEqual(json.loads(bad.stdout)["first_bad_row"], 17)
        ref = subprocess.run(cli + ["verify", "--rpc", "http://192.0.2.1:8545", "--contract", self.contract,
                                    "--ns", self.NS, "--log", str(log)], capture_output=True, text=True)
        self.assertEqual(ref.returncode, 3)
        self.assertIn("refused", json.loads(ref.stdout))


if __name__ == "__main__":
    unittest.main(verbosity=2)
