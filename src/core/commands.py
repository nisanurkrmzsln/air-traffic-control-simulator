"""Komut doğrulama ve uygulama.

Komutlar uçağın *hedef* değerlerini değiştirir; uçak bu hedeflere fiziksel
sınırları içinde ilerler (bkz. motion.py).
"""
from __future__ import annotations

import math
from typing import Any

from src.core.units import normalize_heading
from src.models.aircraft import Aircraft, FlightState
from src.models.command import CommandType
from src.models.waypoint import Waypoint
from src.safety.advisory import ConflictAdvisory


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


def validate_squawk(value: Any) -> str:
    s = str(value).strip()
    if len(s) != 4 or not all(c in "01234567" for c in s):
        raise CommandValidationError("Squawk kodu 0-7 arası 4 haneli sekizlik sayı olmalıdır (örn: 7700)")
    return s


def apply_aircraft_command(command_type: CommandType, ac: Aircraft, value: Any) -> str:
    """Komutu doğrular ve uçağa uygular. Başarılıysa kısa bir açıklama döner."""
    if command_type is CommandType.SET_HEADING:
        ac.target_heading_deg = validate_heading(value)
        ac.route.clear()  # Elle yön komutu rota takibini bırakır
        ac.holding_waypoint_id = None
        if ac.flight_state is FlightState.HOLDING:
            ac.flight_state = FlightState.CRUISE
        return f"hedef yön {ac.target_heading_deg:.0f}°"

    if command_type is CommandType.SET_SPEED:
        ac.target_speed_kt = validate_speed(value, ac)
        return f"hedef hız {ac.target_speed_kt:.0f} kt"

    if command_type is CommandType.SET_ALTITUDE:
        ac.target_altitude_ft = validate_altitude(value, ac)
        return f"hedef irtifa {ac.target_altitude_ft:.0f} ft"

    if command_type is CommandType.ASSIGN_ROUTE:
        ac.route = validate_route(value)
        ac.holding_waypoint_id = None
        return f"{len(ac.route)} waypoint'lik rota atandı"

    if command_type is CommandType.SET_SQUAWK:
        ac.squawk_code = validate_squawk(value)
        if ac.squawk_code == "7700" and not ac.emergency:
            ac.emergency = "MAYDAY"
        elif ac.squawk_code == "7600":
            ac.emergency = "RADIO_FAILURE"
        return f"Squawk kodu {ac.squawk_code} olarak ayarlandı"

    if command_type is CommandType.TRIGGER_EMERGENCY:
        emg_type = str(value).upper() if value else "MAYDAY"
        ac.emergency = emg_type
        ac.squawk_code = "7700"
        return f"Acil durum ilan edildi: {emg_type} (Squawk 7700)"

    if command_type is CommandType.ASSIGN_HOLDING:
        wp_id = str(value).strip().upper()
        if not wp_id:
            raise CommandValidationError("Bekleme (holding) için waypoint kimliği gereklidir")
        ac.holding_waypoint_id = wp_id
        ac.flight_state = FlightState.HOLDING
        ac.holding_timer_s = 0.0
        return f"{wp_id} üzerinde bekleme paterni (holding) atandı"

    if command_type is CommandType.CLEARED_ILS_APPROACH:
        rwy_id = str(value).strip().upper()
        if not rwy_id:
            raise CommandValidationError("Yaklaşma için pist kimliği gereklidir")
        ac.assigned_runway_id = rwy_id
        ac.flight_state = FlightState.APPROACH
        return f"Pist {rwy_id} için ILS yaklaşma ve iniş izni verildi"

    if command_type is CommandType.APPLY_ADVISORY:
        if not isinstance(value, ConflictAdvisory):
            raise CommandValidationError("Geçersiz çözüm önerisi nesnesi")
        adv = value
        if adv.action_type == "HEADING":
            ac.target_heading_deg = normalize_heading(adv.suggested_value)
            ac.route.clear()
            return f"Çözüm uygulandı: {ac.aircraft_id} → Yön {ac.target_heading_deg:.0f}°"
        elif adv.action_type == "ALTITUDE":
            ac.target_altitude_ft = adv.suggested_value
            return f"Çözüm uygulandı: {ac.aircraft_id} → İrtifa {ac.target_altitude_ft:.0f} ft"
        elif adv.action_type == "SPEED":
            ac.target_speed_kt = adv.suggested_value
            return f"Çözüm uygulandı: {ac.aircraft_id} → Hız {ac.target_speed_kt:.0f} kt"
        raise CommandValidationError(f"Bilinmeyen çözüm türü: {adv.action_type}")

    raise CommandValidationError(f"Uçak komutu değil: {command_type.value}")
