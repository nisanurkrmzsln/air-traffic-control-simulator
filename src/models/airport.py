"""Havaalanı, pist (runway) ve ILS yaklaşma veri modelleri."""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

from src.core.units import bearing_deg, normalize_heading


@dataclass
class Runway:
    """Tek bir pist doğrultusu ve ILS yaklaşma konisi."""
    runway_id: str                      # Örn: "35L", "17R", "03", "21"
    start_x: float                      # Pist başı (Touchdown zone) NM
    start_y: float                      # Pist başı NM
    end_x: float                        # Pist sonu NM
    end_y: float                        # Pist sonu NM
    elevation_ft: float = 0.0           # Pist rakımı (ft)
    ils_frequency_mhz: float = 110.3    # ILS Localizer frekansı
    glideslope_deg: float = 3.0         # Standart süzülüş hattı açısı
    ils_cone_length_nm: float = 12.0    # ILS sinyal menzili (NM)
    ils_cone_angle_deg: float = 8.0     # ILS konisi yatay kapsama açısı

    @property
    def heading_deg(self) -> float:
        """Pist yönü (touchdown noktasından pist sonuna doğru)."""
        return bearing_deg(self.start_x, self.start_y, self.end_x, self.end_y)

    @property
    def length_nm(self) -> float:
        """Pist uzunluğu (NM)."""
        return math.hypot(self.end_x - self.start_x, self.end_y - self.start_y)

    def is_in_ils_capture(self, x: float, y: float, altitude_ft: float) -> Tuple[bool, float, float]:
        """Uçağın ILS yaklaşma konisi içinde olup olmadığını ve sapmaları döner.

        Dönüş: (is_captured, lateral_error_nm, vertical_error_ft)
        """
        # Pist başından uçağa olan ters vektör (yaklaşma hattı pist başına doğrudur)
        dx = x - self.start_x
        dy = y - self.start_y
        dist_to_threshold = math.hypot(dx, dy)

        if dist_to_threshold > self.ils_cone_length_nm or dist_to_threshold < 0.1:
            return False, dist_to_threshold, 9999.0

        approach_heading = (self.heading_deg + 180.0) % 360.0
        angle_to_ac = bearing_deg(self.start_x, self.start_y, x, y)
        angle_diff = (angle_to_ac - approach_heading + 180.0) % 360.0 - 180.0

        if abs(angle_diff) > self.ils_cone_angle_deg:
            return False, dist_to_threshold, 9999.0

        # Yatay hata (lateral offset NM)
        lateral_error_nm = dist_to_threshold * math.sin(math.radians(angle_diff))

        # İdeal süzülüş hattı irtifası: 3° = her 1 NM için ~318 ft irtifa
        ideal_alt_ft = self.elevation_ft + (dist_to_threshold * 6076.12 * math.tan(math.radians(self.glideslope_deg)))
        vertical_error_ft = altitude_ft - ideal_alt_ft

        captured = abs(lateral_error_nm) <= 1.5 and abs(vertical_error_ft) <= 1500.0
        return captured, lateral_error_nm, vertical_error_ft


@dataclass
class Airport:
    """Havaalanı ve pistler bütünü."""
    icao_code: str                      # Örn: "LTFM", "LTAC", "LTAI"
    name: str                           # Örn: "İstanbul Havalimanı"
    x: float                            # Merkez X koordinatı (NM)
    y: float                            # Merkez Y koordinatı (NM)
    elevation_ft: float = 300.0         # Meydan irtifası
    transition_altitude_ft: float = 10000.0
    runways: List[Runway] = field(default_factory=list)

    def find_runway(self, runway_id: str) -> Optional[Runway]:
        for r in self.runways:
            if r.runway_id.upper() == runway_id.upper():
                return r
        return None
