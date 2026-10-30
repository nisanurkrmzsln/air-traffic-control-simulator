"""Komut doğrulama ve uygulama.

Komutlar uçağın *hedef* değerlerini değiştirir; uçak bu hedeflere fiziksel
sınırları içinde ilerler (bkz. motion.py).
"""
from __future__ import annotations

import math
from typing import Any

from src.models.aircraft import Aircraft
from src.models.command import CommandType
from src.models.waypoint import Waypoint


class CommandValidationError(ValueError):
    """Geçersiz komut değeri veya hedef."""


def _as_number(value: Any, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise CommandValidationError(f"{label} sayısal olmalıdır")
    if not math.isfinite(value):
        raise CommandValidationError(f"{label} sonlu bir sayı olmalıdır")
    return float(value)


def validate_heading(value: Any) -> float:
    deg = _as_number(value, "Yön")
    if not 0.0 <= deg <= 360.0:
        raise CommandValidationError("Yön 0 ile 360 derece arasında olmalıdır")
    return deg % 360.0


def validate_speed(value: Any, ac: Aircraft) -> float:
    kt = _as_number(value, "Hız")
    if kt < 0:
        raise CommandValidationError("Hız negatif olamaz")
    if not ac.min_speed_kt <= kt <= ac.max_speed_kt:
        raise CommandValidationError(
            f"Hız {ac.min_speed_kt:.0f}-{ac.max_speed_kt:.0f} kt aralığında olmalıdır"
        )
    return kt


def validate_altitude(value: Any, ac: Aircraft) -> float:
    ft = _as_number(value, "İrtifa")
    if not 0.0 <= ft <= ac.max_altitude_ft:
        raise CommandValidationError(
            f"İrtifa 0-{ac.max_altitude_ft:.0f} ft aralığında olmalıdır"
        )
    return ft


def validate_route(value: Any) -> list[Waypoint]:
    if not isinstance(value, (list, tuple)) or not value:
        raise CommandValidationError("Rota en az bir waypoint içermelidir")
    if not all(isinstance(w, Waypoint) for w in value):
        raise CommandValidationError("Rota yalnızca Waypoint nesneleri içerebilir")
    return list(value)


def apply_aircraft_command(command_type: CommandType, ac: Aircraft, value: Any) -> str:
    """Komutu doğrular ve uçağa uygular. Başarılıysa kısa bir açıklama döner."""
    if command_type is CommandType.SET_HEADING:
        ac.target_heading_deg = validate_heading(value)
        ac.route.clear()  # Elle yön komutu rota takibini bırakır
        return f"hedef yön {ac.target_heading_deg:.0f}°"
    if command_type is CommandType.SET_SPEED:
        ac.target_speed_kt = validate_speed(value, ac)
        return f"hedef hız {ac.target_speed_kt:.0f} kt"
    if command_type is CommandType.SET_ALTITUDE:
        ac.target_altitude_ft = validate_altitude(value, ac)
        return f"hedef irtifa {ac.target_altitude_ft:.0f} ft"
    if command_type is CommandType.ASSIGN_ROUTE:
        ac.route = validate_route(value)
        return f"{len(ac.route)} waypoint'lik rota atandı"
    raise CommandValidationError(f"Uçak komutu değil: {command_type.value}")
