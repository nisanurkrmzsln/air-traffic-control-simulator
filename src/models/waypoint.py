"""Waypoint (rota noktası) veri modeli."""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class Waypoint:
    waypoint_id: str
    x: float
    y: float
    altitude_ft: Optional[float] = None

    def __post_init__(self) -> None:
        if not self.waypoint_id:
            raise ValueError("waypoint_id boş olamaz")
        if not (math.isfinite(self.x) and math.isfinite(self.y)):
            raise ValueError("Waypoint konumu sonlu bir sayı olmalıdır")
        if self.altitude_ft is not None and (
            not math.isfinite(self.altitude_ft) or self.altitude_ft < 0
        ):
            raise ValueError("Waypoint irtifası negatif/geçersiz olamaz")
