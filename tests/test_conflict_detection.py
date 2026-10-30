import pytest

from src.models.alert import AlertSeverity
from src.safety.conflict_detection import AlertChangeKind, ConflictDetector, DetectorConfig
from src.safety.separation import (
    SeparationMinima, compute_cpa, first_violation_time,
    horizontal_distance_nm, is_separation_lost, vertical_distance_ft,
)
from src.core.simulation import Simulation
from src.models.event import EventType
from tests.helpers import make_aircraft

MINIMA = SeparationMinima(5.0, 1000.0)


def crossing_pair(alt_b=35000.0, d=15.0):
    a = make_aircraft("A", x=-d, y=0, alt=35000, spd=360, hdg=90)
    b = make_aircraft("B", x=0, y=-d, alt=alt_b, spd=360, hdg=0)
    return a, b


def test_instant_separation_values():
    a = make_aircraft("A", x=0, y=0, alt=30000)
    b = make_aircraft("B", x=3, y=4, alt=31500)
    assert horizontal_distance_nm(a, b) == pytest.approx(5.0)
    assert vertical_distance_ft(a, b) == 1500
    assert not is_separation_lost(a, b, MINIMA)   # dikey yeterli
    b.altitude_ft = 30500
    assert not is_separation_lost(a, b, MINIMA)   # yatay tam 5 NM: eşit, ihlal değil
    b.x, b.y = 3, 3
    assert is_separation_lost(a, b, MINIMA)


def test_cpa_head_on():
    a = make_aircraft("A", x=-10, y=0, spd=360, hdg=90)
    b = make_aircraft("B", x=10, y=0, spd=360, hdg=270)
    r = compute_cpa(a, b)
    assert r.t_cpa_s == pytest.approx(100.0)
    assert r.horizontal_nm == pytest.approx(0.0, abs=1e-9)


def test_cpa_parallel_same_velocity_has_no_division_by_zero():
    a = make_aircraft("A", x=0, y=0, hdg=90)
    b = make_aircraft("B", x=0, y=15, hdg=90)
    r = compute_cpa(a, b)
    assert r.t_cpa_s == 0 and r.horizontal_nm == pytest.approx(15.0)


def test_cpa_diverging_clamps_negative_time_to_zero():
    a = make_aircraft("A", x=0, y=0, hdg=270)
    b = make_aircraft("B", x=10, y=0, hdg=90)
    assert compute_cpa(a, b).t_cpa_s == 0


def test_cpa_clamped_to_horizon():
    a = make_aircraft("A", x=-100, y=0, hdg=90)
    b = make_aircraft("B", x=100, y=0, hdg=270)
    assert compute_cpa(a, b, horizon_s=60).t_cpa_s == 60


def test_parallel_safe_flight_no_alert():  # Test 4
    det = ConflictDetector()
    a = make_aircraft("A", x=0, y=0, hdg=90)
    b = make_aircraft("B", x=0, y=15, hdg=90)
    assert det.evaluate([a, b], 0) == []
    assert det.active_alerts == []


def test_crossing_same_altitude_raises_alert():  # Test 5
    a, b = crossing_pair()
    det = ConflictDetector(DetectorConfig(horizon_s=300, critical_time_s=60))
    ttv = first_violation_time(a, b, MINIMA, 300)
    assert ttv == pytest.approx(114.6, abs=0.5)
    changes = det.evaluate([a, b], 0)
    assert len(changes) == 1 and changes[0].kind is AlertChangeKind.RAISED
    assert changes[0].alert.severity is AlertSeverity.WARNING


def test_different_altitude_no_violation():  # Test 6
    a, b = crossing_pair(alt_b=38000)
    assert first_violation_time(a, b, MINIMA, 600) is None
    assert ConflictDetector().evaluate([a, b], 0) == []


def test_vertical_separation_just_inside_threshold_is_violation():
    a, b = crossing_pair(alt_b=35500)      # 500 ft < 1000 ft
    assert first_violation_time(a, b, MINIMA, 600) is not None
    a, b = crossing_pair(alt_b=36500)      # 1500 ft > 1000 ft
    assert first_violation_time(a, b, MINIMA, 600) is None


def test_level_off_prevents_false_alarm():
    """B 33000'e tırmanıp seviyeleniyor; sabit tırmanma varsayımı yanlış alarm üretirdi."""
    a = make_aircraft("A", x=-15, y=0, alt=35000, hdg=90)
    b = make_aircraft("B", x=0, y=-15, alt=30000, hdg=0,
                      target_altitude_ft=33000, climb_rate_fpm=2000)
    assert first_violation_time(a, b, MINIMA, 300) is None


def test_climb_through_traffic_detected():
    a = make_aircraft("A", x=-15, y=0, alt=35000, hdg=90)
    b = make_aircraft("B", x=0, y=-15, alt=30000, hdg=0,
                      target_altitude_ft=36000, climb_rate_fpm=2000)
    assert first_violation_time(a, b, MINIMA, 300) is not None


def test_critical_when_separation_already_lost():
    a = make_aircraft("A", x=0, y=0)
    b = make_aircraft("B", x=2, y=0)
    sev, ttv = ConflictDetector().classify(a, b)
    assert sev is AlertSeverity.CRITICAL and ttv == 0


def test_info_level_for_near_miss():
    a = make_aircraft("A", x=-15, y=0, hdg=90)
    b = make_aircraft("B", x=-15, y=8, hdg=90)   # paralel, 8 NM: 5'ten büyük, 10'dan küçük
    sev, _ = ConflictDetector().classify(a, b)
    assert sev is AlertSeverity.INFO


def test_alert_lifecycle_no_duplicate_events_per_frame():  # Test 10
    sim = Simulation(dt=1.0)
    a, b = crossing_pair(d=25)
    sim.add_aircraft(a)
    sim.add_aircraft(b)
    sim.run_for(60)   # ihlale girmeden önce, uyarı seviyesi sabit
    raised = [e for e in sim.events if e.event_type is EventType.ALERT_RAISED]
    assert len(raised) == 1
    assert len(sim.detector.active_alerts) == 1
    sim.run_for(400)
    types = [e.event_type for e in sim.events if e.event_type.value.startswith("ALERT")]
    assert types.count(EventType.ALERT_RAISED) == 1
    assert types.count(EventType.ALERT_RESOLVED) == 1
    assert sim.detector.active_alerts == []
    assert len(sim.detector.resolved) == 1
    assert sim.detector.resolved[0].resolved_time_s is not None


def test_severity_escalates_to_critical():
    sim = Simulation(dt=1.0)
    a, b = crossing_pair(d=25)
    sim.add_aircraft(a)
    sim.add_aircraft(b)
    sim.run_for(200)
    assert sim.detector.active_alerts[0].severity is AlertSeverity.CRITICAL
    assert any(e.event_type is EventType.ALERT_CHANGED for e in sim.events)
