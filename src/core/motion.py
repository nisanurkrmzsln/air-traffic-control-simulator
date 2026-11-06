"""Uçak hareket modeli (sabit zaman adımlı, 2B + irtifa + rüzgar/yakıt).

Hedef değerlere (yön, hız, irtifa) performans sınırları içinde yaklaşılır;
hedef aşılmaz ve titreşim oluşmaz.
"""
from __future__ import annotations

import math

from src.core.units import (
    normalize_heading,
    shortest_angle_diff,
    velocity_components,
)
from src.models.aircraft import Aircraft, FlightState

_EPS = 1e-9


def update_heading(ac: Aircraft, dt: float) -> None:
    """Hedef yöne dönüş hızı sınırıyla, en kısa yönden döner."""
    diff = shortest_angle_diff(ac.heading_deg, ac.target_heading_deg)
    max_step = ac.max_turn_rate_deg_s * dt
    if abs(diff) <= max_step + _EPS:
        ac.heading_deg = normalize_heading(ac.target_heading_deg)
    else:
        ac.heading_deg = normalize_heading(ac.heading_deg + math.copysign(max_step, diff))


def update_speed(ac: Aircraft, dt: float) -> None:
    """Hedef hıza ivmelenme/yavaşlama sınırıyla yaklaşır."""
    diff = ac.target_speed_kt - ac.speed_kt
    max_step = ac.acceleration_kt_s * dt
    if abs(diff) <= max_step + _EPS:
        ac.speed_kt = ac.target_speed_kt
    else:
        ac.speed_kt += math.copysign(max_step, diff)


def update_altitude(ac: Aircraft, dt: float) -> None:
    """Hedef irtifaya dikey hız sınırıyla yaklaşır ve uçuş durumunu günceller."""
    diff = ac.target_altitude_ft - ac.altitude_ft
    if abs(diff) < _EPS:
        ac.vertical_speed_fpm = 0.0
    else:
        rate = ac.climb_rate_fpm if diff > 0 else ac.descent_rate_fpm
        max_step = rate * dt / 60.0
        if abs(diff) <= max_step + _EPS:
            ac.altitude_ft = ac.target_altitude_ft
            ac.vertical_speed_fpm = 0.0
        else:
            ac.vertical_speed_fpm = math.copysign(rate, diff)
            ac.altitude_ft += ac.vertical_speed_fpm * dt / 60.0

    if ac.flight_state not in (FlightState.LANDED, FlightState.APPROACH, FlightState.HOLDING):
        if ac.vertical_speed_fpm > 0:
            ac.flight_state = FlightState.CLIMB
        elif ac.vertical_speed_fpm < 0:
            ac.flight_state = FlightState.DESCEND
        else:
            ac.flight_state = FlightState.CRUISE


def update_position(ac: Aircraft, dt: float, wind_vx_kt: float = 0.0, wind_vy_kt: float = 0.0) -> None:
    """x_new = x + (vx + wind_x)*dt ; y_new = y + (vy + wind_y)*dt (v: NM/s)."""
    if ac.flight_state is FlightState.LANDED:
        return
    vx, vy = velocity_components(ac.speed_kt, ac.heading_deg)
    # Rüzgar knot cinsinden NM/saniyeye çevrilir
    ac.x += (vx + wind_vx_kt / 3600.0) * dt
    ac.y += (vy + wind_vy_kt / 3600.0) * dt


def step_aircraft(ac: Aircraft, dt: float, wind_vx_kt: float = 0.0, wind_vy_kt: float = 0.0) -> None:
    """Bir uçağı ``dt`` saniye ilerletir."""
    if dt <= 0 or not math.isfinite(dt):
        raise ValueError("dt pozitif ve sonlu olmalıdır")

    if ac.flight_state is FlightState.LANDED:
        ac.speed_kt = 0.0
        ac.vertical_speed_fpm = 0.0
        return

    update_heading(ac, dt)
    update_speed(ac, dt)
    update_altitude(ac, dt)
    update_position(ac, dt, wind_vx_kt, wind_vy_kt)
    ac.consume_fuel(dt)
