"""Device identification reply."""

from dataclasses import dataclass
from typing import Self

_MODEL_BY_TYPE = {4: "Amica 64 GSM", 20: "Amica 64"}
_LTE_MIN_HARDWARE_ID = 20


@dataclass(frozen=True, slots=True)
class DeviceInfo:
    model: str
    firmware: str
    hardware: str
    web_version: int
    device_type: int
    firmware_id: int
    hardware_id: int

    @classmethod
    def from_reply(cls, reply: bytes, web_version: int) -> Self:
        firmware_id, hardware_id, device_type = reply[0], reply[1], reply[2]
        model = _MODEL_BY_TYPE.get(device_type, f"Unknown (type {device_type})")
        if device_type in _MODEL_BY_TYPE and hardware_id >= _LTE_MIN_HARDWARE_ID:
            model = "Amica 64 LTE"
        return cls(
            model=model,
            firmware=f"{firmware_id // 10}.{firmware_id % 10}",
            hardware=f"{hardware_id // 10}.{hardware_id % 10}",
            web_version=web_version,
            device_type=device_type,
            firmware_id=firmware_id,
            hardware_id=hardware_id,
        )
