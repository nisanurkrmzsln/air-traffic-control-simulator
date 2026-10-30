"""Ayrım (separation) hesapları, CPA/TCPA ve ileriye dönük ihlal tahmini.

Not: Buradaki eşikler yapılandırılabilir *deney parametreleridir*; gerçek
operasyonel ayırma minimumları olarak sunulmamıştır.

Tahmin modeli: yatayda mevcut yön/hızla sabit hızlı hareket; dikeyde hedef
irtifaya ulaşana kadar tırmanma/alçalma, sonra seviye uçuş. İhlal zamanı,
parçalı doğrusal hareket üzerinde analitik aralık hesabıyla bulunur.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Optional, Tuple

from src.core.units import velocity_components
from src.models.aircraft import Aircraft

_EPS = 1e-12


@dataclass(frozen=True)
class SeparationMinima:
    horizontal_nm: float = 5.0
    vertical_ft: float = 1000.0

    def __post_init__(self) -> None:
        if self.horizontal_nm <= 0 or self.vertical_ft <= 0:
            raise ValueError("Ayrım eşikleri pozitif olmalıdır")

    def scaled(self, factor: float) -> "SeparationMinima":
        return SeparationMinima(self.horizontal_nm * factor, self.vertical_ft * factor)


@dataclass(frozen=True)
class CPAResult:
    t_cpa_s: float
    horizontal_nm: float
    vertical_ft: float


def horizontal_distance_nm(a: Aircraft, b: Aircraft) -> float:
    return math.hypot(b.x - a.x, b.y - a.y)


def vertical_distance_ft(a: Aircraft, b: Aircraft) -> float:
    return abs(b.altitude_ft - a.altitude_ft)


def is_separation_lost(a: Aircraft, b: Aircraft, minima: SeparationMinima) -> bool:
    """Yatay VE dikey ayrım aynı anda eşiğin altındaysa ihlal vardır."""
    return (horizontal_distance_nm(a, b) < minima.horizontal_nm
            and vertical_distance_ft(a, b) < minima.vertical_ft)


# --- Dikey hareket yardımcıları -------------------------------------------

def _vertical_rate_fps(ac: Aircraft) -> float:
    diff = ac.target_altitude_ft - ac.altitude_ft
    if abs(diff) < 1e-6:
        return 0.0
    rate_fpm = ac.climb_rate_fpm if diff > 0 else ac.descent_rate_fpm
    return math.copysign(rate_fpm / 60.0, diff)


def _time_to_level_s(ac: Aircraft) -> float:
    rate = abs(_vertical_rate_fps(ac))
    if rate == 0.0:
        return math.inf
    return abs(ac.target_altitude_ft - ac.altitude_ft) / rate


def projected_altitude_ft(ac: Aircraft, t_s: float) -> float:
    return ac.altitude_ft + _vertical_rate_fps(ac) * min(t_s, _time_to_level_s(ac))


# --- CPA / TCPA -------------------------------------------------------------

def _relative_state(a: Aircraft, b: Aircraft) -> Tuple[float, float, float, float]:
    avx, avy = velocity_components(a.speed_kt, a.heading_deg)
    bvx, bvy = velocity_components(b.speed_kt, b.heading_deg)
    return b.x - a.x, b.y - a.y, bvx - avx, bvy - avy


def compute_cpa(a: Aircraft, b: Aircraft, horizon_s: Optional[float] = None) -> CPAResult:
    """Yatay CPA/TCPA: t_cpa = -dot(r, v) / dot(v, v).

    dot(v, v) ~ 0 ise (göreli hareket yok) t_cpa = 0 alınır. Negatif zaman 0'a,
    ``horizon_s`` verilmişse üst sınır olarak ufka kırpılır.
    """
    rx, ry, vx, vy = _relative_state(a, b)
    vv = vx * vx + vy * vy
    t = 0.0 if vv < _EPS else -(rx * vx + ry * vy) / vv
    t = max(t, 0.0)
    if horizon_s is not None:
        t = min(t, horizon_s)
    horizontal = math.hypot(rx + vx * t, ry + vy * t)
    vertical = abs(projected_altitude_ft(b, t) - projected_altitude_ft(a, t))
    return CPAResult(t_cpa_s=t, horizontal_nm=horizontal, vertical_ft=vertical)


# --- İhlal aralığı -----------------------------------------------------------

Interval = Optional[Tuple[float, float]]


def _horizontal_interval(rx: float, ry: float, vx: float, vy: float,
                         dist: float, length: float) -> Interval:
    """|r + v*t| <= dist koşulunun [0, length] içindeki aralığı."""
    a = vx * vx + vy * vy
    c = rx * rx + ry * ry - dist * dist
    if a < _EPS:
        return (0.0, length) if c <= 0 else None
    b = 2.0 * (rx * vx + ry * vy)
    disc = b * b - 4.0 * a * c
    if disc < 0:
        return None
    s = math.sqrt(disc)
    lo, hi = max((-b - s) / (2 * a), 0.0), min((-b + s) / (2 * a), length)
    return (lo, hi) if lo <= hi else None


def _vertical_interval(dz: float, vz: float, limit: float, length: float) -> Interval:
    """|dz + vz*t| <= limit koşulunun [0, length] içindeki aralığı."""
    if abs(vz) < 1e-9:
        return (0.0, length) if abs(dz) <= limit else None
    t1, t2 = (-limit - dz) / vz, (limit - dz) / vz
    lo, hi = max(min(t1, t2), 0.0), min(max(t1, t2), length)
    return (lo, hi) if lo <= hi else None


def first_violation_time(a: Aircraft, b: Aircraft, minima: SeparationMinima,
                         horizon_s: float) -> Optional[float]:
    """[0, horizon_s] içinde yatay+dikey ayrımın ilk ihlal edileceği an (yoksa None)."""
    if horizon_s < 0:
        raise ValueError("horizon_s negatif olamaz")
    rx, ry, vx, vy = _relative_state(a, b)
    dz = b.altitude_ft - a.altitude_ft
    rate_a, rate_b = _vertical_rate_fps(a), _vertical_rate_fps(b)
    level_a, level_b = _time_to_level_s(a), _time_to_level_s(b)

    cuts = sorted({0.0, horizon_s} | {t for t in (level_a, level_b) if 0 < t < horizon_s})
    if len(cuts) == 1:
        cuts = [0.0, 0.0]
    for t0, t1 in zip(cuts, cuts[1:]):
        length = t1 - t0
        h = _horizontal_interval(rx + vx * t0, ry + vy * t0, vx, vy,
                                 minima.horizontal_nm, length)
        if h is None:
            continue
        dz0 = dz + rate_b * min(t0, level_b) - rate_a * min(t0, level_a)
        vz = (rate_b if t0 < level_b else 0.0) - (rate_a if t0 < level_a else 0.0)
        v = _vertical_interval(dz0, vz, minima.vertical_ft, length)
        if v is None:
            continue
        lo, hi = max(h[0], v[0]), min(h[1], v[1])
        if lo <= hi:
            return t0 + lo
    return None
