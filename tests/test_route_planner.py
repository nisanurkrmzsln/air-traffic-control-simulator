import pytest

from src.core.simulation import Simulation
from src.models.event import EventType
from src.models.waypoint import Waypoint
from src.navigation.route_planner import RouteGraph, RouteNotFoundError
from tests.helpers import make_aircraft


def test_aircraft_follows_waypoints_in_order_and_adjusts_altitude():
    sim = Simulation()
    route = [Waypoint("A", 10, 10, 20000), Waypoint("B", 30, 10)]
    sim.add_aircraft(make_aircraft("X", x=0, y=0, alt=30000, spd=400, hdg=0, route=route))
    sim.run_for(600)
    ac = sim.aircraft["X"]
    reached = [e.description for e in sim.events if e.event_type is EventType.WAYPOINT_REACHED]
    assert [r.split()[1] for r in reached] == ["A", "B"]
    assert ac.route == [] and ac.target_altitude_ft == 20000


def test_waypoint_is_not_orbited_when_passed_with_offset():
    sim = Simulation()
    sim.add_aircraft(make_aircraft("X", x=0, y=0, spd=500, hdg=90,
                                   route=[Waypoint("A", 20, 1.5)]))
    sim.run_for(300)
    assert sim.aircraft["X"].route == []


@pytest.fixture
def graph():
    g = RouteGraph()
    for wid, x, y in [("A", 0, 0), ("B", 10, 0), ("C", 10, 10), ("D", 0, 10), ("E", 50, 50)]:
        g.add_waypoint(Waypoint(wid, x, y))
    g.connect("A", "B"); g.connect("B", "C"); g.connect("A", "D"); g.connect("D", "C", cost=100)
    return g


@pytest.mark.parametrize("algo", ["dijkstra", "astar"])
def test_shortest_path(graph, algo):
    path, cost = graph.shortest_path("A", "C", algo)
    assert [w.waypoint_id for w in path] == ["A", "B", "C"]
    assert cost == pytest.approx(20.0)


def test_unreachable_and_unknown_nodes(graph):
    with pytest.raises(RouteNotFoundError):
        graph.shortest_path("A", "E")
    with pytest.raises(KeyError):
        graph.shortest_path("A", "ZZZ")
    with pytest.raises(ValueError):
        graph.shortest_path("A", "C", "bfs")
