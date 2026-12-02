from main import find_scenario
from src.core.scenario import load_scenario, save_scenario
from src.models.aircraft import Aircraft


def test_saved_scenario_recreates_current_traffic(tmp_path):
    source = find_scenario("S08")
    sim = source.build_simulation()
    sim.step()
    added = Aircraft("DERS101", 10, 15, 12000, 220, 90, target_heading_deg=180)
    sim.add_aircraft(added)

    path = tmp_path / "Final.json"
    save_scenario(path, source, sim)
    restored = load_scenario(path).build_simulation()

    assert restored.aircraft == sim.aircraft
    assert restored.time_s == 0
