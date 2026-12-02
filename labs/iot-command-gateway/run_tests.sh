#!/usr/bin/env bash
# One command: tests + load run. Writes evidence/test-run.txt and evidence/load-run*.json.
set -euo pipefail
cd "$(dirname "$0")"
command -v mosquitto >/dev/null || { echo "mosquitto is required (e.g. pacman -S mosquitto / apt install mosquitto)"; exit 2; }
if [ ! -x .venv/bin/python ]; then
  uv venv -q .venv -p 3.12
  uv pip install -q -p .venv -r requirements.txt
fi
PY=.venv/bin/python
mkdir -p evidence
OUT=evidence/test-run.txt
scrub() { sed -e "s|$PWD|.|g" -e "s|$HOME|~|g"; }
{
  echo "# iot-command-gateway test run"
  echo "date_utc: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "os: $(uname -sr) $(uname -m)"
  echo "cpu: $(grep -m1 'model name' /proc/cpuinfo | cut -d: -f2 | sed 's/^ //') ($(nproc) threads)"
  echo "python: $($PY -c 'import platform;print(platform.python_version())')"
  echo "paho-mqtt: $($PY -c 'import paho.mqtt;print(paho.mqtt.__version__)')"
  echo "pytest: $($PY -c 'import pytest;print(pytest.__version__)')"
  echo "mosquitto: $($PY -c 'from iotgw.harness import mosquitto_version;print(mosquitto_version())')"
  echo "transport: private mosquitto on 127.0.0.1, random port; simulated devices only"
  echo
  echo "## pytest"
} > "$OUT"
set +e
$PY -m pytest -v -p no:cacheprovider tests 2>&1 | scrub | tee -a "$OUT"
rc=${PIPESTATUS[0]}
set -e
[ "$rc" -eq 0 ] || { echo "pytest failed ($rc)" | tee -a "$OUT"; exit "$rc"; }

run_load() { # name, env...
  local name=$1; shift
  echo; echo "## load: $name"
  env "$@" $PY loadrun.py | scrub
} 
{
  run_load "16 clients, 3000 submits, TCP_NODELAY on" LOAD_OUT=load-run.json
  run_load "1 client, 300 submits, TCP_NODELAY on" LOAD_TOTAL=300 LOAD_CLIENTS=1 LOAD_OUT=load-run-1client.json
  run_load "1 client, 300 submits, TCP_NODELAY off (baseline)" IOTGW_NODELAY=0 LOAD_TOTAL=300 LOAD_CLIENTS=1 LOAD_OUT=load-run-1client-nodelay-off.json
} 2>&1 | tee -a "$OUT"
echo; echo "evidence written: $OUT evidence/load-run*.json"
