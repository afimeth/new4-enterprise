"""Capability allowlists per device kind. A device only accepts what is listed."""
TEMPLATES = {
    "relay": {"set": {"on": {"type": "bool"}}, "get": {}},
    "thermostat": {"set_target": {"celsius": {"type": "number", "min": 10, "max": 28}}, "get": {}},
    "sensor": {"read": {}},
}


def policy_for(devices: dict) -> dict:
    """devices: {device_id: kind} -> {device_id: allowlist}"""
    return {dev: TEMPLATES[kind] for dev, kind in devices.items()}
