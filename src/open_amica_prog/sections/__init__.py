"""Typed decode and encode of the 12 programming sections."""

from . import (
    areas,
    bus_modules,
    codes,
    communicator,
    digital_transmission,
    general,
    outputs,
    rooms,
    scenarios,
    sms,
    special_alarms,
    time_programs,
    zones,
    zones_extra,
)
from .model import Table

TABLES: tuple[Table, ...] = tuple(
    t
    for module in (
        zones,
        zones_extra,
        areas,
        special_alarms,
        communicator,
        sms,
        digital_transmission,
        general,
        codes,
        outputs,
        bus_modules,
        time_programs,
        scenarios,
        rooms,
    )
    for t in module.TABLES
)
