"""Simülasyon olay kaydı modeli."""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Optional


class EventType(str, Enum):
    SIM_STARTED = "SIM_STARTED"
    SIM_PAUSED = "SIM_PAUSED"
    SIM_RESUMED = "SIM_RESUMED"
    SIM_RESET = "SIM_RESET"
    AIRCRAFT_ADDED = "AIRCRAFT_ADDED"
    COMMAND_APPLIED = "COMMAND_APPLIED"
    COMMAND_REJECTED = "COMMAND_REJECTED"
    WAYPOINT_REACHED = "WAYPOINT_REACHED"
    ALERT_RAISED = "ALERT_RAISED"
    ALERT_CHANGED = "ALERT_CHANGED"
    ALERT_RESOLVED = "ALERT_RESOLVED"


@dataclass(frozen=True)
class Event:
    sim_time_s: float
    event_type: EventType
    description: str
    aircraft_id: Optional[str] = None
    command_id: Optional[int] = None
