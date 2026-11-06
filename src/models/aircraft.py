"""Uçak veri modeli."""
from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass, field
from enum import Enum
from typing import Deque, Dict, List, Optional, Tuple

from src.core.units import normalize_heading
from src.models.waypoint import Waypoint


class FlightState(str, Enum):
    CRUISE = "CRUISE"
    CLIMB = "CLIMB"
    DESCEND = "DESCEND"
    APPROACH = "APPROACH"
    LANDED = "LANDED"
    HOLDING = "HOLDING"


# Havacılıkta yaygın uçak tipleri için standart performans profilleri
AIRCRAFT_PERFORMANCE_PROFILES: Dict[str, dict] = {
    "B738": {
        "min_speed_kt": 135.0, "max_speed_kt": 460.0, "max_altitude_ft": 41000.0,
        "max_turn_rate_deg_s": 3.0, "acceleration_kt_s": 2.5,
        "climb_rate_fpm": 2500.0, "descent_rate_fpm": 2200.0, "fuel_burn_rate_kg_s": 0.68
    },
    "A320": {
        "min_speed_kt": 130.0, "max_speed_kt": 470.0, "max_altitude_ft": 39800.0,
        "max_turn_rate_deg_s": 3.0, "acceleration_kt_s": 2.3,
        "climb_rate_fpm": 2400.0, "descent_rate_fpm": 2000.0, "fuel_burn_rate_kg_s": 0.65
    },
    "B77W": {
        "min_speed_kt": 150.0, "max_speed_kt": 510.0, "max_altitude_ft": 43100.0,
        "max_turn_rate_deg_s": 2.5, "acceleration_kt_s": 1.8,
        "climb_rate_fpm": 2800.0, "descent_rate_fpm": 2400.0, "fuel_burn_rate_kg_s": 1.80
    },
    "C172": {
        "min_speed_kt": 55.0, "max_speed_kt": 135.0, "max_altitude_ft": 14000.0,
        "max_turn_rate_deg_s": 4.5, "acceleration_kt_s": 3.0,
        "climb_rate_fpm": 700.0, "descent_rate_fpm": 700.0, "fuel_burn_rate_kg_s": 0.015
    },
    "F16": {
        "min_speed_kt": 140.0, "max_speed_kt": 750.0, "max_altitude_ft": 50000.0,
        "max_turn_rate_deg_s": 6.0, "acceleration_kt_s": 5.0,
        "climb_rate_fpm": 8000.0, "descent_rate_fpm": 6000.0, "fuel_burn_rate_kg_s": 1.20
    },
}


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

    # Gelişmiş ATC ve Operasyonel Alanlar
    squawk_code: str = "2000"
    emergency: Optional[str] = None          # None, "MAYDAY", "PAN_PAN", "RADIO_FAILURE", "LOW_FUEL"
    fuel_kg: float = 10000.0                 # Kalan yakıt (kg)
    fuel_burn_rate_kg_s: float = 0.60        # Yakıt tüketim hızı (kg/saniye)
    destination_airport: str = ""            # Hedef havaalanı ICAO (örn. "LTFM")
    assigned_runway_id: Optional[str] = None # İniş için tahsis edilen pist ("35L")
    holding_waypoint_id: Optional[str] = None# Bekleme noktası
    holding_timer_s: float = 0.0             # Bekleme turu zamanlayıcısı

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

    def consume_fuel(self, dt_s: float) -> None:
        """Yakıt tüketir ve gerekirse acil durum uyarısı bayrağını tetikler."""
        if self.flight_state is FlightState.LANDED:
            return
        consumed = self.fuel_burn_rate_kg_s * dt_s
        self.fuel_kg = max(0.0, self.fuel_kg - consumed)
        if self.fuel_kg < 1200.0 and self.emergency is None:
            self.emergency = "LOW_FUEL"
            self.squawk_code = "7700"
