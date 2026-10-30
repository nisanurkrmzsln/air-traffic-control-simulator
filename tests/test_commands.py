import math

import pytest

from src.core.simulation import SimState, Simulation
from src.models.aircraft import Aircraft
from src.models.command import CommandStatus, CommandType
from src.models.waypoint import Waypoint
from tests.helpers import make_aircraft


@pytest.fixture
def sim():
    s = Simulation(dt=1.0)
    s.add_aircraft(make_aircraft("THY431", hdg=90))
    return s


def test_heading_command_sets_target_and_aircraft_turns_gradually(sim):
    cmd = sim.submit_command(CommandType.SET_HEADING, "THY431", 240)
    ac = sim.aircraft["THY431"]
    assert cmd.status is CommandStatus.APPLIED and ac.target_heading_deg == 240
    sim.step()
    assert 90 < ac.heading_deg < 240   # anında sıçramaz
    sim.run_for(100)
    assert ac.heading_deg == pytest.approx(240)


def test_speed_and_altitude_commands(sim):
    assert sim.submit_command(CommandType.SET_SPEED, "THY431", 400).status is CommandStatus.APPLIED
    assert sim.submit_command(CommandType.SET_ALTITUDE, "THY431", 35000).status is CommandStatus.APPLIED
    ac = sim.aircraft["THY431"]
    assert ac.target_speed_kt == 400 and ac.target_altitude_ft == 35000


@pytest.mark.parametrize("ctype,value", [
    (CommandType.SET_SPEED, -50),          # Test 8: negatif hız
    (CommandType.SET_SPEED, 5000),
    (CommandType.SET_HEADING, 400),
    (CommandType.SET_HEADING, -10),
    (CommandType.SET_ALTITUDE, -100),
    (CommandType.SET_ALTITUDE, 99999),
    (CommandType.SET_HEADING, float("nan")),
    (CommandType.SET_SPEED, math.inf),
    (CommandType.SET_SPEED, "hızlı"),
    (CommandType.SET_HEADING, None),
    (CommandType.SET_HEADING, True),
])
def test_invalid_values_rejected_without_crash_and_no_state_change(sim, ctype, value):
    ac = sim.aircraft["THY431"]
    before = (ac.target_heading_deg, ac.target_speed_kt, ac.target_altitude_ft)
    cmd = sim.submit_command(ctype, "THY431", value)
    assert cmd.status is CommandStatus.REJECTED and cmd.message
    assert (ac.target_heading_deg, ac.target_speed_kt, ac.target_altitude_ft) == before


def test_unknown_aircraft_rejected(sim):
    cmd = sim.submit_command(CommandType.SET_HEADING, "XXX", 90)
    assert cmd.status is CommandStatus.REJECTED


def test_heading_360_is_normalized_to_0(sim):
    sim.submit_command(CommandType.SET_HEADING, "THY431", 360)
    assert sim.aircraft["THY431"].target_heading_deg == 0


def test_assign_route_validation(sim):
    ok = sim.submit_command(CommandType.ASSIGN_ROUTE, "THY431", [Waypoint("A", 10, 10)])
    assert ok.status is CommandStatus.APPLIED and len(sim.aircraft["THY431"].route) == 1
    assert sim.submit_command(CommandType.ASSIGN_ROUTE, "THY431", []).status is CommandStatus.REJECTED
    assert sim.submit_command(CommandType.ASSIGN_ROUTE, "THY431", ["A"]).status is CommandStatus.REJECTED


def test_control_commands(sim):
    sim.start()
    sim.submit_command(CommandType.PAUSE_SIMULATION)
    assert sim.state is SimState.PAUSED
    sim.submit_command(CommandType.RESUME_SIMULATION)
    assert sim.state is SimState.RUNNING
    sim.submit_command(CommandType.RESET_SIMULATION)
    assert sim.state is SimState.STOPPED


def test_command_history_and_timestamps(sim):
    sim.run_for(5)
    cmd = sim.submit_command(CommandType.SET_SPEED, "THY431", 300)
    assert cmd.created_time_s == 5 and cmd.applied_time_s == 5
    assert cmd in sim.commands
