"""Meteorolojik hava durumu ve fırtına hücreleri (Cumulonimbus / CB)."""
from __future__ import annotations

import math
from dataclasses import dataclass
from enum import Enum


class WeatherSeverity(str, Enum):
    MODERATE = "MODERATE"   # Orta şiddetli yağış
    SEVERE = "SEVERE"       # Şiddetli fırtına / türbülans
    EXTREME = "EXTREME"     # Aşırı fırtına / dolu / yıldırımlı CB


@dataclass
class WeatherCell:
    """Hareket eden dinamik fırtına / hava hücresi."""
    cell_id: str
    center_x: float
    center_y: float
    radius_nm: float
    severity: WeatherSeverity = WeatherSeverity.SEVERE
    top_altitude_ft: float = 38000.0
    drift_vx_kt: float = 15.0       # Doğu yönünde sürüklenme hızı (kt)
    drift_vy_kt: float = -5.0       # Güney yönünde sürüklenme hızı (kt)

    def step(self, dt_s: float) -> None:
        """Hücreyi rüzgar / sürüklenme hızına göre zaman adımı kadar ilerletir."""
        # knot -> NM/saniye = kt / 3600.0
        self.center_x += (self.drift_vx_kt / 3600.0) * dt_s
        self.center_y += (self.drift_vy_kt / 3600.0) * dt_s

    def contains(self, x: float, y: float, altitude_ft: float) -> bool:
        """Uçağın fırtına hücresi içinde olup olmadığını kontrol eder."""
        if altitude_ft > self.top_altitude_ft:
            return False  # Uçak fırtınanın üstünden uçuyor (overflight)
        dist = math.hypot(x - self.center_x, y - self.center_y)
        return dist <= self.radius_nm
