"""In-memory fake panel for tests and development: no real hardware involved."""

from .faults import ALWAYS, Faults
from .panel import PanelSimulator, synthetic_image

__all__ = ["ALWAYS", "Faults", "PanelSimulator", "synthetic_image"]
