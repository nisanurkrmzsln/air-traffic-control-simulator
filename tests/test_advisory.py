"""Otomatik çözüm önerisi algoritması testleri."""
from main import find_scenario
from src.models.command import CommandStatus, CommandType
from src.models.aircraft import Aircraft
from src.safety.advisory import find_resolution_advisory
from src.safety.separation import SeparationMinima, compute_cpa


def test_advisory_generates_safe_resolution():
    # Kesişen rotalarda iki uçak (aynı irtifa FL300, 300 kt)
    # A uçağı batıdan doğuya (090°), B uçağı güneyden kuzeye (000°)
    a = Aircraft("THY1", x=-10.0, y=0.0, altitude_ft=30000.0, speed_kt=300.0, heading_deg=90.0)
    b = Aircraft("PGT2", x=0.0, y=-10.0, altitude_ft=30000.0, speed_kt=300.0, heading_deg=0.0)

    # Başlangıçta CPA neredeyse 0 NM (çarpışma rotası)
    init_cpa = compute_cpa(a, b, 300.0)
    assert init_cpa.horizontal_nm < 1.0

    # Çözüm önerisi üret
    adv = find_resolution_advisory(a, b, SeparationMinima(horizontal_nm=5.0, vertical_ft=1000.0), horizon_s=300.0)
    assert adv is not None

    # Tavsiyenin sağladığı güvenlik kontrolü
    assert adv.expected_cpa_nm >= 5.0 or adv.expected_cpa_alt_diff_ft >= 1000.0
    assert adv.target_aircraft_id in ("THY1", "PGT2")
    assert adv.action_type in ("HEADING", "ALTITUDE", "SPEED")


def test_s03_applies_recommended_turn():
    sim = find_scenario("S03").build_simulation()
    sim.step()
    advisory = next(a for a in sim.get_active_advisories() if a.action_type == "HEADING")
    aircraft = sim.aircraft[advisory.target_aircraft_id]
    original_heading = aircraft.heading_deg
    command = sim.submit_command(CommandType.APPLY_ADVISORY, aircraft.aircraft_id, advisory)
    assert command.status == CommandStatus.APPLIED
    assert aircraft.target_heading_deg == advisory.suggested_value
    sim.step()
    assert aircraft.heading_deg != original_heading
