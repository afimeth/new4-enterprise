#!/usr/bin/env bash
# One-command test run. Writes evidence/test-run.txt (full log) and evidence/e2e-gas.json.
# Local only: the end-to-end test starts its own anvil node on a random 127.0.0.1 port.
set -uo pipefail
cd "$(dirname "$0")"
export PATH="$HOME/.foundry/bin:$PATH"
mkdir -p evidence
OUT=evidence/test-run.txt
FAIL=0

run() {  # run a step, keep going, remember failures
  echo; echo "### $*"
  "$@"; rc=$?
  echo "### exit $rc"
  [ $rc -eq 0 ] || FAIL=1
}

mutant() {  # name, sed expression: the suite must FAIL on the mutated contract
  local name="$1" expr="$2" dir
  dir=$(mktemp -d)
  cp -r src test foundry.toml "$dir"/
  sed -i "$expr" "$dir/src/ReceiptAnchor.sol"
  if cmp -s src/ReceiptAnchor.sol "$dir/src/ReceiptAnchor.sol"; then
    echo "mutant $name: sed did not change the source (setup error)"; FAIL=1; rm -rf "$dir"; return
  fi
  local res; res=$(cd "$dir" && forge test 2>&1)
  local all passed failed
  all=$(grep -oE '\b(testFuzz|test|invariant)_[A-Za-z0-9_]+' <<<"$res" | sort -u)
  passed=$(grep -E '^\[PASS\]' <<<"$res" | grep -oE '\b(testFuzz|test|invariant)_[A-Za-z0-9_]+' | sort -u)
  failed=$(comm -23 <(echo "$all") <(echo "$passed") | tr '\n' ' ')
  if grep -q "failed;" <<<"$res" && ! grep -qE ' 0 failed' <<<"$(grep 'tests passed' <<<"$res")"; then
    echo "mutant $name: KILLED by: $failed"
  else
    echo "mutant $name: SURVIVED"; FAIL=1
  fi
  rm -rf "$dir"
}

{
  echo "receipt-anchor test run"
  echo "date_utc: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "forge:  $(forge --version | head -1)"
  echo "anvil:  $(anvil --version | head -1)"
  echo "cast:   $(cast --version | head -1)"
  echo "python: $(python3 --version)"
  echo "solc:   $(grep solc_version foundry.toml)"

  run forge build --force
  run forge test
  run forge test --gas-report --match-contract ReceiptAnchorTest

  echo; echo "### mutation check (each mutant must be killed by the Foundry suite)"
  mutant no-publisher-check 's/if (msg.sender != publisherOf\[ns\]) revert NotPublisher(ns, msg.sender);//'
  mutant seq-overwrite      's/if (seq != last + 1)/if (seq > last + 1 || seq == 0)/'
  mutant no-count-check     's/if (count <= prevCount)/if (false)/'
  mutant admin-anyone       's/if (msg.sender != admin) revert NotAdmin();//'
  mutant zero-head-allowed  's/if (head == bytes32(0)) revert ZeroHead();//'

  run python3 -I tests/test_e2e.py -v

  echo
  if [ $FAIL -eq 0 ]; then echo "RESULT: ALL STEPS PASSED"; else echo "RESULT: FAILURES (see above)"; fi
} 2>&1 | sed "s#$HOME#~#g" | tee "$OUT"
grep -q "RESULT: ALL STEPS PASSED" "$OUT"
