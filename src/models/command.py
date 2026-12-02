"""Komut veri modeli."""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any, Optional


class CommandType(str, Enum):
    SET_HEADING = "SET_HEADING"
    SET_ALTITUDE = "SET_ALTITUDE"
    SET_SPEED = "SET_SPEED"
    ASSIGN_ROUTE = "ASSIGN_ROUTE"
    SET_SQUAWK = "SET_SQUAWK"
    ASSIGN_HOLDING = "ASSIGN_HOLDING"
    CLEARED_ILS_APPROACH = "CLEARED_ILS_APPROACH"
    TRIGGER_EMERGENCY = "TRIGGER_EMERGENCY"
    REMOVE_AIRCRAFT = "REMOVE_AIRCRAFT"
    SPAWN_AIRCRAFT = "SPAWN_AIRCRAFT"
    APPLY_ADVISORY = "APPLY_ADVISORY"
    PAUSE_SIMULATION = "PAUSE_SIMULATION"
    RESUME_SIMULATION = "RESUME_SIMULATION"
    RESET_SIMULATION = "RESET_SIMULATION"


class CommandStatus(str, Enum):
    PENDING = "PENDING"
    APPLIED = "APPLIED"
    REJECTED = "REJECTED"


AIRCRAFT_COMMANDS = {
    CommandType.SET_HEADING,
    CommandType.SET_ALTITUDE,
    CommandType.SET_SPEED,
    CommandType.ASSIGN_ROUTE,
    CommandType.SET_SQUAWK,
    CommandType.ASSIGN_HOLDING,
    CommandType.CLEARED_ILS_APPROACH,
    CommandType.TRIGGER_EMERGENCY,
    CommandType.APPLY_ADVISORY,
}


@dataclass
class Command:
    command_id: int
    command_type: CommandType
    aircraft_id: Optional[str] = None
    value: Any = None
    created_time_s: float = 0.0
    applied_time_s: Optional[float] = None
    status: CommandStatus = CommandStatus.PENDING
    message: str = ""
