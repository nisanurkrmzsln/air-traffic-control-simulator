from src.core.simulation import Simulation
from src.models.command import CommandType
from src.models.event import EventType
from src.storage.event_repository import EventRepository
from tests.helpers import make_aircraft


def test_events_are_persisted_and_queryable(tmp_path):
    db = tmp_path / "events.db"
    with EventRepository(db, run_label="t1") as repo:
        sim = Simulation()
        repo.attach(sim)
        sim.add_aircraft(make_aircraft("A"))
        sim.submit_command(CommandType.SET_SPEED, "A", 300)
        sim.submit_command(CommandType.SET_SPEED, "A", -5)
        assert repo.count() == len(sim.events) == 3
        rejected = repo.list_events(EventType.COMMAND_REJECTED)
        assert len(rejected) == 1 and rejected[0].aircraft_id == "A"
    with EventRepository(db) as again:   # kalıcılık
        assert again.count() == 3
