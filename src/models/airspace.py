"""Yasak ve tahditli hava sahası modelleri (Restricted / Prohibited Areas)."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Tuple


@dataclass
class RestrictedArea:
    """Yasak / tahditli uçuş bölgesi (No-Fly Zone)."""
    area_id: str
    name: str
    polygon: List[Tuple[float, float]] = field(default_factory=list)  # (x, y) köşe noktaları NM
    lower_altitude_ft: float = 0.0
    upper_altitude_ft: float = 50000.0
    active: bool = True

    def contains(self, x: float, y: float, altitude_ft: float) -> bool:
        """Işın gönderme (Ray-Casting) algoritması ile noktanın poligon içinde olup olmadığını sınar."""
        if not self.active:
            return False
        if altitude_ft < self.lower_altitude_ft or altitude_ft > self.upper_altitude_ft:
            return False
        if len(self.polygon) < 3:
            return False

        inside = False
        n = len(self.polygon)
        p1x, p1y = self.polygon[0]
        for i in range(n + 1):
            p2x, p2y = self.polygon[i % n]
            if y > min(p1y, p2y):
                if y <= max(p1y, p2y):
                    if x <= max(p1x, p2x):
                        if p1y != p2y:
                            xinters = (y - p1y) * (p2x - p1x) / (p2y - p1y) + p1x
                        if p1x == p2x or x <= xinters:
                            inside = not inside
            p1x, p1y = p2x, p2y

        return inside
