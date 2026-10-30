from pathlib import Path

import pytest

from src.core.scenario import ScenarioError, list_scenarios, load_scenario
from src.core.simulation import ScheduledCommand, SimState, Simulation
from src.models.command import CommandType
from src.models.event import EventType
from tests.helpers import make_aircraft


def snapshot(sim):
    return {k: (round(a.x, 9), round(a.y, 9), a.altitude_ft, a.heading_deg, a.speed_kt)
            for k, a in sim.aircraft.items()}


def test_multiple_aircraft_simulated_together():
    sim = Simulation()
    sim.add_aircraft(make_aircraft("A", hdg=90))
    sim.add_aircraft(make_aircraft("B", y=50, hdg=0))
    sim.run_for(10)
    assert sim.aircraft["A"].x > 0 and sim.aircraft["B"].y > 50


def test_duplicate_aircraft_id_rejected():
    sim = Simulation()
    sim.add_aircraft(make_aircraft("A"))
    with pytest.raises(ValueError):
        sim.add_aircraft(make_aircraft("A"))


def test_pause_freezes_time_and_positions():  # Test 7
    sim = Simulation()
    sim.add_aircraft(make_aircraft("A"))
    sim.start()
    sim.advance(5.0)
    t, pos = sim.time_s, snapshot(sim)
    assert t == 5.0
    sim.pause()
    assert sim.advance(10.0) == 0
    assert sim.time_s == t and snapshot(sim) == pos
    sim.resume()
    sim.advance(2.0)
    assert sim.time_s == 7.0


def test_advance_ignored_when_stopped_and_time_multiplier():
    sim = Simulation()
    sim.add_aircraft(make_aircraft("A"))
    assert sim.advance(5.0) == 0
    sim.start()
    sim.set_time_multiplier(10)
    sim.advance(1.0)
    assert sim.time_s == 10.0
    with pytest.raises(ValueError):
        sim.set_time_multiplier(0)


def test_reset_restores_initial_state():
    sim = Simulation()
    sim.add_aircraft(make_aircraft("A", x=3, y=4))
    initial = snapshot(sim)
    sim.submit_command(CommandType.SET_HEADING, "A", 200)
    sim.run_for(30)
    sim.reset()
    assert sim.time_s == 0 and sim.state is SimState.STOPPED
    assert snapshot(sim) == initial
    assert sim.aircraft["A"].target_heading_deg == 90
    assert [e.event_type for e in sim.events] == [EventType.SIM_RESET]


def test_rendering_rate_independent_of_step():
    """Arayüz kare hızı sonucu değiştirmemeli (NFR: sabit dt)."""
    a, b = Simulation(), Simulation()
    for s in (a, b):
        s.add_aircraft(make_aircraft("A"))
        s.start()
    a.advance(10.0)
    for _ in range(100):
        b.advance(0.1)
    assert snapshot(a) == snapshot(b)


def test_scheduled_command_runs_at_time():
    sim = Simulation()
    sim.add_aircraft(make_aircraft("A", hdg=90))
    sim.schedule_command(ScheduledCommand(10, CommandType.SET_HEADING, "A", 180))
    sim.run_for(9)
    assert sim.aircraft["A"].target_heading_deg == 90
    sim.run_for(2)
    assert sim.aircraft["A"].target_heading_deg == 180


def test_all_bundled_scenarios_load_and_run():
    paths = list_scenarios()
    assert len(paths) >= 8
    for path in paths:
        sc = load_scenario(path)
        sim = sc.build_simulation()
        assert len(sim.aircraft) >= 1
        sim.run_for(min(sc.duration_s, 120))


def run_scenario(sid, seconds=None):
    path = next(p for p in list_scenarios() if p.stem.startswith(sid))
    sc = load_scenario(path)
    sim = sc.build_simulation()
    sim.run_for(seconds or sc.duration_s)
    return sim


def test_seeded_scenario_is_reproducible():  # Test 9
    s1, s2 = run_scenario("S08"), run_scenario("S08")
    assert snapshot(s1) == snapshot(s2)
    assert [(e.sim_time_s, e.description) for e in s1.events] == \
           [(e.sim_time_s, e.description) for e in s2.events]


def test_reset_and_rerun_reproduces_same_result():
    sim = run_scenario("S06", 200)
    first_pos, first_events = snapshot(sim), [(e.sim_time_s, e.description) for e in sim.events]
    sim.reset()
    sim.run_for(200)
    assert snapshot(sim) == first_pos
    assert [(e.sim_time_s, e.description) for e in sim.events if e.event_type is not EventType.SIM_RESET] \
        == [x for x in first_events if "eklendi" not in x[1]]


def test_different_seed_gives_different_traffic():
    path = next(p for p in list_scenarios() if p.stem.startswith("S08"))
    sc = load_scenario(path)
    assert snapshot(sc.build_simulation(seed=1)) != snapshot(sc.build_simulation(seed=2))


def test_scenario_expectations():
    assert run_scenario("S02").detector.resolved == [] and run_scenario("S02").detector.active_alerts == []
    assert not [e for e in run_scenario("S04").events if e.event_type is EventType.ALERT_RAISED]
    s03 = run_scenario("S03")
    assert any("KRİTİK" in e.description for e in s03.events)
    s05 = run_scenario("S05")
    assert any(e.event_type is EventType.ALERT_RESOLVED for e in s05.events)
    assert not any("KRİTİK" in e.description for e in s05.events)


def test_invalid_scenario_file(tmp_path: Path):
    bad = tmp_path / "bad.json"
    bad.write_text("{ not json", encoding="utf-8")
    with pytest.raises(ScenarioError):
        load_scenario(bad)
    missing = tmp_path / "missing.json"
    missing.write_text('{"name": "x"}', encoding="utf-8")
    with pytest.raises(ScenarioError):
        load_scenario(missing)
