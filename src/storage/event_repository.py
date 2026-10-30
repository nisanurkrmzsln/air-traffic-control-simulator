"""Olay kayıtlarını SQLite'a yazan basit depo."""
from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import List, Optional

from src.models.event import Event, EventType


class EventRepository:
    def __init__(self, db_path: str | Path = ":memory:", run_label: str = "") -> None:
        self.run_label = run_label
        self._conn = sqlite3.connect(str(db_path))
        self._conn.execute(
            """CREATE TABLE IF NOT EXISTS events (
                   id INTEGER PRIMARY KEY AUTOINCREMENT,
                   run_label TEXT NOT NULL DEFAULT '',
                   sim_time_s REAL NOT NULL,
                   event_type TEXT NOT NULL,
                   description TEXT NOT NULL,
                   aircraft_id TEXT,
                   command_id INTEGER
               )"""
        )
        self._conn.commit()

    def add_event(self, event: Event) -> None:
        self._conn.execute(
            "INSERT INTO events (run_label, sim_time_s, event_type, description, aircraft_id, command_id)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (self.run_label, event.sim_time_s, event.event_type.value,
             event.description, event.aircraft_id, event.command_id),
        )
        self._conn.commit()

    def attach(self, simulation) -> None:
        """Simülasyonun tüm olaylarını otomatik kaydet."""
        simulation.subscribe(self.add_event)

    def list_events(self, event_type: Optional[EventType] = None,
                    limit: Optional[int] = None) -> List[Event]:
        query = "SELECT sim_time_s, event_type, description, aircraft_id, command_id FROM events"
        params: list = []
        if event_type is not None:
            query += " WHERE event_type = ?"
            params.append(event_type.value)
        query += " ORDER BY id"
        if limit is not None:
            query += " LIMIT ?"
            params.append(limit)
        return [Event(t, EventType(et), d, a, c)
                for t, et, d, a, c in self._conn.execute(query, params)]

    def count(self) -> int:
        return self._conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]

    def close(self) -> None:
        self._conn.close()

    def __enter__(self) -> "EventRepository":
        return self

    def __exit__(self, *exc) -> None:
        self.close()
