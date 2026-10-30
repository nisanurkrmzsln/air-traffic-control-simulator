import pytest

from src.core.motion import step_aircraft
from src.core.units import shortest_angle_diff
from src.models.aircraft import Aircraft, FlightState
from tests.helpers import make_aircraft


def run(ac, seconds, dt=1.0):
    for _ in range(int(seconds / dt)):
        step_aircraft(ac, dt)


def test_straight_flight_360kt_east_10s_is_1nm():  # Test 1
    ac = make_aircraft(spd=360, hdg=90)
    run(ac, 10)
    assert ac.x == pytest.approx(1.0, abs=1e-9)
    assert ac.y == pytest.approx(0.0, abs=1e-9)


def test_north_heading_moves_along_y():
    ac = make_aircraft(spd=360, hdg=0)
    run(ac, 10)
    assert ac.y == pytest.approx(1.0) and ac.x == pytest.approx(0.0, abs=1e-9)


def test_shortest_turn_359_to_1_is_plus_2():  # Test 2
    assert shortest_angle_diff(359, 1) == pytest.approx(2.0)
    assert shortest_angle_diff(1, 359) == pytest.approx(-2.0)
    ac = make_aircraft(hdg=359, target_heading_deg=1)
    step_aircraft(ac, 1.0)
    assert ac.heading_deg == pytest.approx(1.0)  # 2° <= 3°/s: tek adımda, kısa yoldan


def test_turn_is_rate_limited_and_does_not_overshoot():
    ac = make_aircraft(hdg=0, target_heading_deg=90, max_turn_rate_deg_s=3)
    step_aircraft(ac, 1.0)
    assert ac.heading_deg == pytest.approx(3.0)
    run(ac, 60)
    assert ac.heading_deg == pytest.approx(90.0)


def test_climb_600fpm_30s_gains_300ft():  # Test 3
    ac = make_aircraft(alt=10000, target_altitude_ft=20000, climb_rate_fpm=600)
    run(ac, 30)
    assert ac.altitude_ft == pytest.approx(10300.0)
    assert ac.flight_state is FlightState.CLIMB
    assert ac.vertical_speed_fpm == 600


def test_altitude_levels_off_exactly_at_target():
    ac = make_aircraft(alt=10000, target_altitude_ft=10250, climb_rate_fpm=600)
    run(ac, 60)
    assert ac.altitude_ft == 10250
    assert ac.vertical_speed_fpm == 0 and ac.flight_state is FlightState.CRUISE


def test_descent():
    ac = make_aircraft(alt=10000, target_altitude_ft=9000, descent_rate_fpm=1000)
    run(ac, 30)
    assert ac.altitude_ft == pytest.approx(9500.0)
    assert ac.flight_state is FlightState.DESCEND


def test_speed_changes_with_acceleration_limit():
    ac = make_aircraft(spd=300, target_speed_kt=320, acceleration_kt_s=2)
    run(ac, 5)
    assert ac.speed_kt == pytest.approx(310.0)
    run(ac, 30)
    assert ac.speed_kt == 320


@pytest.mark.parametrize("kwargs", [
    dict(spd=-1), dict(alt=-10), dict(aircraft_id=""), dict(x=float("nan")),
])
def test_invalid_aircraft_rejected(kwargs):
    with pytest.raises(ValueError):
        make_aircraft(**kwargs)


def test_invalid_dt_rejected():
    with pytest.raises(ValueError):
        step_aircraft(make_aircraft(), 0)
