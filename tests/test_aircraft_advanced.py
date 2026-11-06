"""Gelişmiş uçak dinamiği, yakıt, squawk ve simülasyon entegrasyon testleri."""
from src.core.simulation import Simulation
from src.models.aircraft import Aircraft, FlightState
from src.models.airport import Airport, Runway
from src.models.command import CommandType
from src.models.event import EventType


def test_aircraft_fuel_consumption():
    ac = Aircraft("THY10", x=0.0, y=0.0, altitude_ft=10000.0, speed_kt=250.0, heading_deg=90.0,
                  fuel_kg=1300.0, fuel_burn_rate_kg_s=10.0)
    # 20 saniye yakıt harca: 200 kg harcanır, 1100 kg kalır -> LOW_FUEL tetiklenmeli
    ac.consume_fuel(20.0)
    assert ac.fuel_kg == 1100.0
    assert ac.emergency == "LOW_FUEL"
    assert ac.squawk_code == "7700"


def test_command_set_squawk():
    sim = Simulation()
    ac = Aircraft("THY20", x=0.0, y=0.0, altitude_ft=10000.0, speed_kt=250.0, heading_deg=90.0)
    sim.add_aircraft(ac)

    # Geçerli squawk
    cmd = sim.submit_command(CommandType.SET_SQUAWK, "THY20", "7700")
    assert ac.squawk_code == "7700"
    assert ac.emergency == "MAYDAY"

    # Geçersiz squawk (8 ve 9 sekizlik tabanda olamaz)
    cmd_bad = sim.submit_command(CommandType.SET_SQUAWK, "THY20", "8900")
    assert cmd_bad.status.value == "REJECTED"


def test_ils_approach_and_landing():
    sim = Simulation(dt=1.0)
    rwy = Runway("36", start_x=0.0, start_y=0.0, end_x=0.0, end_y=2.0, elevation_ft=100.0)
    apt = Airport("LTFM", "İstanbul", x=0.0, y=0.0, runways=[rwy])
    sim.add_airport(apt)

    # Uçak pistin 0.2 NM güneyinde, pist irtifasında
    ac = Aircraft("THY_LAND", x=0.0, y=-0.2, altitude_ft=150.0, speed_kt=140.0, heading_deg=0.0,
                  flight_state=FlightState.APPROACH, assigned_runway_id="36")
    sim.add_aircraft(ac)

    # Bir adım ilerle: iniş gerçekleşmeli
    sim.step()
    assert ac.flight_state is FlightState.LANDED
    assert ac.speed_kt == 0.0
    assert sim.successful_landings == 1
    assert any(e.event_type is EventType.AIRCRAFT_LANDED for e in sim.events)
