"""Birim dönüşümleri ve açı/vektör yardımcıları.

Projede kullanılan birimler:
    mesafe  -> deniz mili (NM)
    hız     -> knot (NM/saat)
    irtifa  -> feet (ft)
    zaman   -> saniye (s)
    açı     -> derece, kuzeyden saat yönünde (x doğu, y kuzey)
"""
from __future__ import annotations

import math

SECONDS_PER_HOUR = 3600.0
SECONDS_PER_MINUTE = 60.0


def knots_to_nm_per_s(speed_kt: float) -> float:
    return speed_kt / SECONDS_PER_HOUR


def fpm_to_ft_per_s(rate_fpm: float) -> float:
    return rate_fpm / SECONDS_PER_MINUTE


def normalize_heading(deg: float) -> float:
    """Açıyı [0, 360) aralığına getirir."""
    return deg % 360.0


def shortest_angle_diff(current_deg: float, target_deg: float) -> float:
    """current -> target için işaretli en kısa dönüş farkı, [-180, 180).

    Pozitif değer sağa (saat yönü), negatif değer sola dönüş demektir.
    Örn. 359° -> 1° için +2 döner.
    """
    return (target_deg - current_deg + 180.0) % 360.0 - 180.0


def velocity_components(speed_kt: float, heading_deg: float) -> tuple[float, float]:
    """Yer hızını (vx, vy) olarak NM/s cinsinden verir."""
    v = knots_to_nm_per_s(speed_kt)
    rad = math.radians(heading_deg)
    return v * math.sin(rad), v * math.cos(rad)


def bearing_deg(x1: float, y1: float, x2: float, y2: float) -> float:
    """(x1, y1) noktasından (x2, y2) noktasına kuzeyden saat yönünde yön açısı."""
    return math.degrees(math.atan2(x2 - x1, y2 - y1)) % 360.0
