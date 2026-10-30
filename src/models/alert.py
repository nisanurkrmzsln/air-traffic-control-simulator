"""Çarpışma/yakınlaşma uyarısı modeli."""
from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum
from typing import Optional, Tuple


class AlertSeverity(IntEnum):
    INFO = 1      # Bilgi: yakınlaşma izleniyor
    WARNING = 2   # Uyarı: tahmin ufkunda ayırma ihlali bekleniyor
    CRITICAL = 3  # Kritik: ayırma ihlal edildi veya çok yakında edilecek

    @property
    def label(self) -> str:
        return {1: "BİLGİ", 2: "UYARI", 3: "KRİTİK"}[int(self)]


@dataclass
class Alert:
    alert_id: int
    aircraft_ids: Tuple[str, str]
    severity: AlertSeverity
    created_time_s: float
    updated_time_s: float
    horizontal_nm: float
    vertical_ft: float
    time_to_violation_s: Optional[float] = None
    cpa_time_s: float = 0.0
    cpa_horizontal_nm: float = 0.0
    resolved_time_s: Optional[float] = None

    @property
    def is_active(self) -> bool:
        return self.resolved_time_s is None

    def describe(self) -> str:
        a, b = self.aircraft_ids
        text = (f"{a} / {b} — yatay {self.horizontal_nm:.1f} NM, "
                f"dikey {self.vertical_ft:.0f} ft")
        if self.time_to_violation_s is not None:
            text += f", ihlale ~{self.time_to_violation_s:.0f} s"
        return text
