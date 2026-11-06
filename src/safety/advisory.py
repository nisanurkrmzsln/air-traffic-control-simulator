"""Otomatik Çarpışma Çözüm Önerisi Sistemi (Conflict Resolution Advisory Engine).

İki uçak arasında tehlikeli bir yakınlaşma tespit edildiğinde, kontrolöre
en az sapma ile ayrımı yeniden sağlayan manevra önerisi üretir.
"""
from __future__ import annotations

import copy
from dataclasses import dataclass
from typing import List, Optional, Tuple

from src.core.units import normalize_heading
from src.models.aircraft import Aircraft
from src.safety.separation import SeparationMinima, compute_cpa


@dataclass
class ConflictAdvisory:
    """Tavsiye edilen manevra."""
    target_aircraft_id: str
    other_aircraft_id: str
    action_type: str            # "HEADING", "ALTITUDE", "SPEED"
    suggested_value: float      # Yeni hedef açı, irtifa (ft) veya hız (kt)
    expected_cpa_nm: float      # Bu manevra sonrası beklenen en yakın mesafe
    expected_cpa_alt_diff_ft: float
    explanation: str

    def short_text(self) -> str:
        if self.action_type == "HEADING":
            return f"{self.target_aircraft_id} → Yön {self.suggested_value:.0f}° (CPA {self.expected_cpa_nm:.1f} NM)"
        elif self.action_type == "ALTITUDE":
            return f"{self.target_aircraft_id} → FL{self.suggested_value/100:.0f} (CPA {self.expected_cpa_nm:.1f} NM)"
        else:
            return f"{self.target_aircraft_id} → Hız {self.suggested_value:.0f} kt (CPA {self.expected_cpa_nm:.1f} NM)"


def find_resolution_advisory(a: Aircraft, b: Aircraft,
                             minima: Optional[SeparationMinima] = None,
                             horizon_s: float = 300.0) -> Optional[ConflictAdvisory]:
    """İki uçak arasındaki çatışmayı çözmek için en uygun manevrayı bulur."""
    if minima is None:
        minima = SeparationMinima()

    safe_h_nm = minima.horizontal_nm * 1.25  # %25 güvenlik marjı (örn: 6.25 NM)
    safe_v_ft = minima.vertical_ft * 1.5     # %50 dikey güvenlik marjı (örn: 1500 ft)

    candidates: List[Tuple[float, ConflictAdvisory]] = []

    # 1. Yön Manevrası (Heading changes: ±20°, ±30°, ±45°)
    heading_offsets = [25.0, -25.0, 40.0, -40.0, 60.0, -60.0]
    for target, other in ((a, b), (b, a)):
        for d_deg in heading_offsets:
            sim_target = copy.deepcopy(target)
            new_hdg = normalize_heading(sim_target.heading_deg + d_deg)
            sim_target.heading_deg = new_hdg
            sim_target.target_heading_deg = new_hdg

            cpa = compute_cpa(sim_target, other, horizon_s)
            alt_diff = abs(sim_target.altitude_ft - other.altitude_ft)

            if cpa.horizontal_nm >= safe_h_nm or alt_diff >= safe_v_ft:
                cost = abs(d_deg)  # Daha az dönüş açısı daha düşük maliyet
                direction_str = "sağa" if d_deg > 0 else "sola"
                exp = (f"{target.aircraft_id} uçağını {direction_str} {abs(d_deg):.0f}° çevirerek ({new_hdg:.0f}°), "
                       f"tahmini CPA mesafesini {cpa.horizontal_nm:.1f} NM seviyesine çıkarın.")
                adv = ConflictAdvisory(
                    target_aircraft_id=target.aircraft_id,
                    other_aircraft_id=other.aircraft_id,
                    action_type="HEADING",
                    suggested_value=new_hdg,
                    expected_cpa_nm=cpa.horizontal_nm,
                    expected_cpa_alt_diff_ft=alt_diff,
                    explanation=exp
                )
                candidates.append((cost, adv))

    # 2. İrtifa Manevrası (Altitude changes: +2000 ft, -2000 ft)
    for target, other in ((a, b), (b, a)):
        for d_alt in [2000.0, -2000.0, 3000.0, -3000.0]:
            new_alt = target.altitude_ft + d_alt
            if new_alt < 2000.0 or new_alt > target.max_altitude_ft:
                continue

            sim_target = copy.deepcopy(target)
            sim_target.altitude_ft = new_alt
            sim_target.target_altitude_ft = new_alt

            cpa = compute_cpa(sim_target, other, horizon_s)
            alt_diff = abs(new_alt - other.altitude_ft)

            if alt_diff >= safe_v_ft:
                cost = 100.0 + abs(d_alt) / 100.0  # İrtifa değişikliği yön manevrasından biraz daha maliyetli kabul edilir
                act = "tırmandırarak" if d_alt > 0 else "alçaltarak"
                exp = (f"{target.aircraft_id} uçağını FL{new_alt/100:03.0f} seviyesine {act}, "
                       f"dikey ayrımı {alt_diff:,.0f} ft seviyesine yükseltin.")
                adv = ConflictAdvisory(
                    target_aircraft_id=target.aircraft_id,
                    other_aircraft_id=other.aircraft_id,
                    action_type="ALTITUDE",
                    suggested_value=new_alt,
                    expected_cpa_nm=cpa.horizontal_nm,
                    expected_cpa_alt_diff_ft=alt_diff,
                    explanation=exp
                )
                candidates.append((cost, adv))

    if not candidates:
        return None

    # En düşük maliyetli (en konforlu ve az saptıran) tavsiyeyi seç
    candidates.sort(key=lambda item: item[0])
    return candidates[0][1]
