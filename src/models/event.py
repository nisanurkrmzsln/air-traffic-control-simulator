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
    AIRCRAFT_REMOVED = "AIRCRAFT_REMOVED"
    AIRCRAFT_ADDED = "AIRCRAFT_ADDED"
    COMMAND_APPLIED = "COMMAND_APPLIED"
    COMMAND_REJECTED = "COMMAND_REJECTED"
    WAYPOINT_REACHED = "WAYPOINT_REACHED"
    ALERT_RAISED = "ALERT_RAISED"
    ALERT_CHANGED = "ALERT_CHANGED"
    ALERT_RESOLVED = "ALERT_RESOLVED"
    EMERGENCY_DECLARED = "EMERGENCY_DECLARED"
    APPROACH_CLEARED = "APPROACH_CLEARED"
    AIRCRAFT_LANDED = "AIRCRAFT_LANDED"
    HOLDING_ASSIGNED = "HOLDING_ASSIGNED"
    AIRSPACE_VIOLATION = "AIRSPACE_VIOLATION"
    WEATHER_TURBULENCE = "WEATHER_TURBULENCE"
    ADVISORY_ISSUED = "ADVISORY_ISSUED"


@dataclass(frozen=True)
class Event:
    sim_time_s: float
    event_type: EventType
    description: str
    aircraft_id: Optional[str] = None
    command_id: Optional[int] = None
