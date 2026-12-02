import os
import sys
import uuid

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from iotgw.harness import start_broker  # noqa: E402


@pytest.fixture(scope="session")
def broker():
    proc, port = start_broker()
    yield port
    proc.terminate()
    proc.wait(5)


@pytest.fixture
def ns():
    return "t" + uuid.uuid4().hex[:10]


@pytest.fixture
def stack(broker, ns, tmp_path):
    """Factory: build a gateway + devices on a fresh topic namespace."""
    from iotgw.devices import KINDS
    from iotgw.gateway import Gateway
    from iotgw.policy import policy_for

    made = {"gw": None, "devs": []}

    def build(devices: dict, dev_kwargs=None, **gw_kwargs):
        dev_kwargs = dev_kwargs or {}
        gw = Gateway("127.0.0.1", broker, ns, policy_for(devices), str(tmp_path / "receipts.jsonl"),
                     **gw_kwargs)
        made["gw"] = gw
        devs = {}
        for dev_id, kind in devices.items():
            d = KINDS[kind](dev_id, "127.0.0.1", broker, ns, **dev_kwargs.get(dev_id, {}))
            devs[dev_id] = d
            made["devs"].append(d)
        return gw, devs

    yield build
    for d in made["devs"]:
        try:
            d._c.loop_stop()
            d._c.disconnect()
        except Exception:
            pass
    if made["gw"]:
        made["gw"].close()
