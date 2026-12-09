from __future__ import annotations

from dataclasses import dataclass

IMAGE_SIZE = 21711
BLOCK_SIZE = 238

SUPPORTED_FIRMWARE = frozenset({"6.8"})
SUPPORTED_WEB_VERSIONS = frozenset({1})


@dataclass(frozen=True, slots=True)
class Segment:
    key: str
    address: int
    length: int

    @property
    def end(self) -> int:
        return self.address + self.length


@dataclass(frozen=True, slots=True)
class Section(Segment):
    label_it: str
    label_en: str
    requires: tuple[str, ...] = ()


FULL = Segment("full", 0, IMAGE_SIZE)

EXTRA_SEGMENTS: tuple[Segment, ...] = (
    Segment("header", 10, 392),
    Segment("clipsir", 18319, 82),
    Segment("zone_ex", 18401, 1),
    Segment("siren_rf", 18402, 33),
    Segment("general_ex", 18435, 256),
    Segment("ip_tx", 18691, 399),
    Segment("modbus_ex", 19090, 100),
    Segment("sensor_bus", 19190, 256),
    Segment("modbus_aux_ex", 19446, 320),
    Segment("zone_aux", 19766, 398),
    Segment("output_aux", 20164, 841),
    Segment("radio_wt", 21005, 706),
)

SECTIONS: tuple[Section, ...] = (
    Section("zones", 402, 5679, "Zone", "Zones", ("zone_ex", "sensor_bus", "zone_aux")),
    Section("special_alarms", 6081, 18, "Allarmi speciali", "Special alarms"),
    Section(
        "communicator", 6099, 417, "Comunicatore telefonico", "Communicator", ("clipsir", "ip_tx")
    ),
    Section("sms_messages", 6516, 288, "Messaggi SMS", "SMS messages"),
    Section(
        "digital_transmission",
        6804,
        240,
        "Trasmissione digitale",
        "Digital transmission",
        ("ip_tx",),
    ),
    Section(
        "general_functions", 7044, 59, "Funzioni generali", "General functions", ("general_ex",)
    ),
    Section("codes", 7103, 1993, "Codici", "Codes"),
    Section("outputs", 9096, 1596, "Uscite", "Outputs", ("output_aux",)),
    Section(
        "bus_modules",
        10692,
        4347,
        "Moduli su bus",
        "Bus modules",
        (
            "header",
            "siren_rf",
            "modbus_ex",
            "sensor_bus",
            "modbus_aux_ex",
            "output_aux",
            "radio_wt",
        ),
    ),
    Section("time_programs", 15039, 1432, "Programmatore orario", "Time programs"),
    Section("scenarios", 16471, 1080, "Scenari", "Scenarios"),
    Section("rooms", 17551, 768, "Ambienti", "Rooms"),
)

_EXTRAS_BY_KEY = {s.key: s for s in EXTRA_SEGMENTS}
_SECTIONS_BY_KEY = {s.key: s for s in SECTIONS}


def section(key: str) -> Section:
    try:
        return _SECTIONS_BY_KEY[key]
    except KeyError:
        raise KeyError(f"unknown section: {key}") from None


def blocks_for(length: int) -> int:
    return -(-length // BLOCK_SIZE)


def plan_ranges(keys: list[str] | tuple[str, ...] | None = None) -> list[Segment]:
    """Return the memory ranges to read for the given section keys, in address order.

    All 12 sections (or None) give the single full-image range. Otherwise each section and the
    extra segments it needs are read once, each as its own range.
    """
    selected = {section(k).key for k in (keys if keys is not None else _SECTIONS_BY_KEY)}
    if len(selected) == len(SECTIONS):
        return [FULL]
    chosen: dict[str, Segment] = {}
    for key in selected:
        sec = _SECTIONS_BY_KEY[key]
        chosen[sec.key] = Segment(sec.key, sec.address, sec.length)
        for extra in sec.requires:
            chosen[extra] = _EXTRAS_BY_KEY[extra]
    return sorted(chosen.values(), key=lambda s: s.address)
