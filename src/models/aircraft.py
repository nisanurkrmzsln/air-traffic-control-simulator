"""Uçak veri modeli."""
from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass, field
from enum import Enum
from typing import Deque, List, Optional, Tuple

from src.core.units import normalize_heading
from src.models.waypoint import Waypoint


class FlightState(str, Enum):
    CRUISE = "CRUISE"
    CLIMB = "CLIMB"
    DESCEND = "DESCEND"


@dataclass
class Aircraft:
    """Tek bir sanal uçak.

    Konum yerel düzlemde NM, irtifa ft, hız knot, yön derece (kuzeyden saat yönünde).
    ``target_*`` alanları komutla verilen hedeflerdir; uçak bunlara performans
    sınırları içinde yaklaşır.
    """

    aircraft_id: str
    x: float
    y: float
    altitude_ft: float
    speed_kt: float
    heading_deg: float
    vertical_speed_fpm: float = 0.0
    target_heading_deg: Optional[float] = None
    target_speed_kt: Optional[float] = None
    target_altitude_ft: Optional[float] = None
    flight_state: FlightState = FlightState.CRUISE
    route: List[Waypoint] = field(default_factory=list)

    # Performans sınırları
    aircraft_type: str = "GENERIC"
    min_speed_kt: float = 120.0
    max_speed_kt: float = 550.0
    max_altitude_ft: float = 45000.0
    max_turn_rate_deg_s: float = 3.0
    acceleration_kt_s: float = 2.0
    climb_rate_fpm: float = 2000.0
    descent_rate_fpm: float = 2000.0

    # Radar izi (arayüz için)
    trail: Deque[Tuple[float, float]] = field(
        default_factory=lambda: deque(maxlen=40), repr=False, compare=False
    )

    def __post_init__(self) -> None:
        if not isinstance(self.aircraft_id, str) or not self.aircraft_id.strip():
            raise ValueError("aircraft_id boş olamaz")
        numeric = {
            "x": self.x, "y": self.y, "altitude_ft": self.altitude_ft,
            "speed_kt": self.speed_kt, "heading_deg": self.heading_deg,
        }
        for name, value in numeric.items():
            if isinstance(value, bool) or not math.isfinite(value):
                raise ValueError(f"{name} sonlu bir sayı olmalıdır")
        if self.speed_kt < 0:
            raise ValueError("speed_kt negatif olamaz")
        if self.altitude_ft < 0:
            raise ValueError("altitude_ft negatif olamaz")
        for name in ("max_turn_rate_deg_s", "acceleration_kt_s",
                     "climb_rate_fpm", "descent_rate_fpm"):
            if getattr(self, name) <= 0:
                raise ValueError(f"{name} pozitif olmalıdır")

        self.heading_deg = normalize_heading(self.heading_deg)
        if self.target_heading_deg is None:
            self.target_heading_deg = self.heading_deg
        else:
            self.target_heading_deg = normalize_heading(self.target_heading_deg)
        if self.target_speed_kt is None:
            self.target_speed_kt = self.speed_kt
        if self.target_altitude_ft is None:
            self.target_altitude_ft = self.altitude_ft
