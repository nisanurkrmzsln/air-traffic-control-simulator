from main import find_scenario
from src.core.scenario import load_scenario, save_scenario
from src.core.simulation import ScheduledCommand
from src.models.aircraft import Aircraft
from src.models.command import CommandStatus, CommandType
from src.models.event import EventType


def test_remove_aircraft_preserves_other_traffic_and_saved_layout(tmp_path):
    scenario = find_scenario("S01")
    sim = scenario.build_simulation()
    other = next(iter(sim.aircraft.values()))
    sim.add_aircraft(Aircraft("DEMO", other.x, other.y, other.altitude_ft,
                              other.speed_kt, other.heading_deg))
    for target in ("DEMO", other.aircraft_id):
        sim.schedule_command(ScheduledCommand(3, CommandType.SET_HEADING, target, 45))
    sim.step()
    assert sim.detector.active_alerts

    command = sim.submit_command(CommandType.REMOVE_AIRCRAFT, "DEMO")
    assert command.status == CommandStatus.APPLIED
    assert sim.events[-1].event_type == EventType.AIRCRAFT_REMOVED
    assert not sim.detector.active_alerts
    assert sim.aircraft == {other.aircraft_id: other}
    assert [c.aircraft_id for c in sim.pending_commands] == [other.aircraft_id]

    path = tmp_path / "remaining.json"
    save_scenario(path, scenario, sim)
    restored = load_scenario(path).build_simulation()
    assert restored.aircraft == sim.aircraft
    restored.run_for(5)
    assert restored.aircraft[other.aircraft_id].target_heading_deg == 45
    sim.reset()
    assert "DEMO" not in sim.aircraft
