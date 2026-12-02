"""Start/stop a private mosquitto broker bound to 127.0.0.1 on a free port.

The broker runs as a child process with a throwaway config: loopback listener
only, anonymous clients allowed (loopback lab), no persistence.
"""
import os
import shutil
import socket
import subprocess
import tempfile
import time


NODELAY = os.environ.get("IOTGW_NODELAY", "1") != "0"  # set 0 to reproduce the slow baseline


def nodelay(client):
    """paho does not set TCP_NODELAY; without it small publish/ack packets wait
    on Nagle + delayed ACK (about 82 ms per sequential command measured on
    loopback here, under 1 ms with it set; see the README)."""
    sock = client.socket()
    if sock is not None and NODELAY:
        sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def start_broker():
    exe = shutil.which("mosquitto")
    if not exe:
        raise RuntimeError("mosquitto not found; install it (see README)")
    port = free_port()
    cfg_dir = tempfile.mkdtemp(prefix="iotgw-")
    cfg = os.path.join(cfg_dir, "mosquitto.conf")
    with open(cfg, "w") as fh:
        fh.write(f"listener {port} 127.0.0.1\nallow_anonymous true\npersistence false\n"
                 "max_queued_messages 10000\n"
                 f"set_tcp_nodelay {'true' if NODELAY else 'false'}\n")
    proc = subprocess.Popen([exe, "-c", cfg], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    end = time.monotonic() + 10
    while time.monotonic() < end:
        try:
            socket.create_connection(("127.0.0.1", port), timeout=0.2).close()
            return proc, port
        except OSError:
            time.sleep(0.05)
    proc.kill()
    raise RuntimeError("broker did not start")


def mosquitto_version():
    out = subprocess.run(["mosquitto", "-h"], capture_output=True, text=True)
    first = (out.stdout or out.stderr).splitlines()[0]
    return first.split("mosquitto version")[-1].strip().split()[0] if "version" in first else first
