"""Uçak çiftleri için risk sınıflandırması ve uyarı yaşam döngüsü.

Aynı durum için her adımda yeni uyarı üretilmez: her çiftin tek bir aktif
uyarısı vardır; yalnızca ortaya çıkma, seviye değişimi ve çözülme olay üretir.
"""
from __future__ import annotations

import itertools
import math
from dataclasses import dataclass
from enum import Enum
from typing import Dict, Iterable, List, NamedTuple, Optional, Tuple

from src.models.aircraft import Aircraft
from src.models.alert import Alert, AlertSeverity
from src.core.units import velocity_components
from src.safety.separation import (
    SeparationMinima,
    compute_cpa,
    first_violation_time,
    horizontal_distance_nm,
    is_separation_lost,
    vertical_distance_ft,
)


class AlertChangeKind(str, Enum):
    RAISED = "RAISED"
    CHANGED = "CHANGED"
    RESOLVED = "RESOLVED"


class AlertChange(NamedTuple):
    kind: AlertChangeKind
    alert: Alert
    previous_severity: Optional[AlertSeverity] = None


@dataclass(frozen=True)
class DetectorConfig:
    minima: SeparationMinima = SeparationMinima()
    horizon_s: float = 300.0        # Tahmin ufku
    critical_time_s: float = 60.0   # Bu süre içinde ihlal bekleniyorsa KRİTİK
    info_factor: float = 2.0        # BİLGİ için eşiklerin çarpanı

    def __post_init__(self) -> None:
        if self.horizon_s <= 0 or self.critical_time_s < 0 or self.info_factor < 1:
            raise ValueError("Geçersiz DetectorConfig değerleri")


class ConflictDetector:
    def __init__(self, config: Optional[DetectorConfig] = None) -> None:
        self.config = config or DetectorConfig()
        self._active: Dict[Tuple[str, str], Alert] = {}
        self.resolved: List[Alert] = []
        self._next_id = 1

    # -- Durum ---------------------------------------------------------------
    @property
    def active_alerts(self) -> List[Alert]:
        return sorted(self._active.values(),
                      key=lambda a: (-int(a.severity), a.aircraft_ids))

    def severity_by_aircraft(self) -> Dict[str, AlertSeverity]:
        result: Dict[str, AlertSeverity] = {}
        for alert in self._active.values():
            for ac_id in alert.aircraft_ids:
                if ac_id not in result or alert.severity > result[ac_id]:
                    result[ac_id] = alert.severity
        return result

    def reset(self) -> None:
        self._active.clear()
        self.resolved.clear()
        self._next_id = 1

    # -- Sınıflandırma ---------------------------------------------------------
    def classify(self, a: Aircraft, b: Aircraft) -> Tuple[Optional[AlertSeverity], Optional[float]]:
        cfg = self.config
        if is_separation_lost(a, b, cfg.minima):
            return AlertSeverity.CRITICAL, 0.0
        ttv = first_violation_time(a, b, cfg.minima, cfg.horizon_s)
        if ttv is not None:
            sev = AlertSeverity.CRITICAL if ttv <= cfg.critical_time_s else AlertSeverity.WARNING
            return sev, ttv
        wide = cfg.minima.scaled(cfg.info_factor)
        if first_violation_time(a, b, wide, cfg.horizon_s) is not None:
            return AlertSeverity.INFO, None
        return None, None

    def _too_far_to_matter(self, a: Aircraft, b: Aircraft) -> bool:
        """Hızlı eleme: ufuk içinde geniş eşiğe girmesi imkânsızsa True."""
        avx, avy = velocity_components(a.speed_kt, a.heading_deg)
        bvx, bvy = velocity_components(b.speed_kt, b.heading_deg)
        rel_speed = math.hypot(bvx - avx, bvy - avy)
        reach = rel_speed * self.config.horizon_s + self.config.minima.horizontal_nm * self.config.info_factor
        return horizontal_distance_nm(a, b) > reach

    # -- Ana döngü ---------------------------------------------------------------
    def evaluate(self, aircraft: Iterable[Aircraft], time_s: float) -> List[AlertChange]:
        """Tüm çiftleri değerlendirir; yalnızca durum değişimlerini döndürür."""
        changes: List[AlertChange] = []
        seen: set[Tuple[str, str]] = set()
        ordered = sorted(aircraft, key=lambda ac: ac.aircraft_id)

        for a, b in itertools.combinations(ordered, 2):
            key = (a.aircraft_id, b.aircraft_id)
            if self._too_far_to_matter(a, b):
                continue
            severity, ttv = self.classify(a, b)
            if severity is None:
                continue
            seen.add(key)
            cpa = compute_cpa(a, b, self.config.horizon_s)
            metrics = dict(
                horizontal_nm=horizontal_distance_nm(a, b),
                vertical_ft=vertical_distance_ft(a, b),
                time_to_violation_s=ttv,
                cpa_time_s=cpa.t_cpa_s,
                cpa_horizontal_nm=cpa.horizontal_nm,
                updated_time_s=time_s,
            )
            alert = self._active.get(key)
            if alert is None:
                alert = Alert(alert_id=self._next_id, aircraft_ids=key,
                              severity=severity, created_time_s=time_s, **metrics)
                self._next_id += 1
                self._active[key] = alert
                changes.append(AlertChange(AlertChangeKind.RAISED, alert))
            else:
                previous = alert.severity
                for name, value in metrics.items():
                    setattr(alert, name, value)
                if severity != previous:
                    alert.severity = severity
                    changes.append(AlertChange(AlertChangeKind.CHANGED, alert, previous))

        for key in [k for k in self._active if k not in seen]:
            changes.append(self._resolve(key, time_s))
        return changes

    def remove_aircraft(self, aircraft_id: str, time_s: float) -> List[AlertChange]:
        affected = [pair for pair in self._active if aircraft_id in pair]
        return [self._resolve(pair, time_s) for pair in affected]

    def _resolve(self, pair: Tuple[str, str], time_s: float) -> AlertChange:
        alert = self._active.pop(pair)
        alert.resolved_time_s = time_s
        self.resolved.append(alert)
        return AlertChange(AlertChangeKind.RESOLVED, alert)
