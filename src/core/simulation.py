"""Simülasyon yöneticisi.

Arayüzden bağımsızdır: ``step()`` sabit ``dt`` ile bir adım ilerletir,
``advance(real_dt)`` ise arayüzün gerçek zamanlı çizim döngüsünü simülasyon
adımlarına çevirir. Aynı başlangıç durumu, dt ve seed aynı sonucu üretir.
"""
from __future__ import annotations

import copy
import math
from dataclasses import dataclass
from enum import Enum
from typing import Any, Callable, Dict, List, Optional

from src.core.commands import CommandValidationError, apply_aircraft_command
from src.core.motion import step_aircraft
from src.models.aircraft import Aircraft
from src.models.command import AIRCRAFT_COMMANDS, Command, CommandStatus, CommandType
from src.models.event import Event, EventType
from src.models.waypoint import Waypoint
from src.navigation.route_planner import update_route_guidance
from src.safety.conflict_detection import AlertChangeKind, ConflictDetector, DetectorConfig

EventListener = Callable[[Event], None]


class SimState(str, Enum):
    STOPPED = "STOPPED"
    RUNNING = "RUNNING"
    PAUSED = "PAUSED"


@dataclass(frozen=True)
class ScheduledCommand:
    time_s: float
    command_type: CommandType
    aircraft_id: Optional[str] = None
    value: Any = None


class Simulation:
    MAX_STEPS_PER_ADVANCE = 2000

    def __init__(self, dt: float = 1.0, seed: Optional[int] = None,
                 detector_config: Optional[DetectorConfig] = None,
                 trail_interval_s: float = 5.0) -> None:
        if dt <= 0 or not math.isfinite(dt):
            raise ValueError("dt pozitif ve sonlu olmalıdır")
        self.dt = dt
        self.seed = seed
        self.trail_interval_s = trail_interval_s
        self.detector = ConflictDetector(detector_config)
        self.aircraft: Dict[str, Aircraft] = {}
        self.map_waypoints: List[Waypoint] = []   # Radarda gösterilen sabit noktalar
        self.events: List[Event] = []
        self.commands: List[Command] = []
        self.state = SimState.STOPPED
        self.time_multiplier = 1.0
        self.step_count = 0

        self._accumulator = 0.0
        self._listeners: List[EventListener] = []
        self._initial_aircraft: Dict[str, Aircraft] = {}
        self._scheduled: List[ScheduledCommand] = []
        self._scheduled_index = 0
        self._next_command_id = 1

    # -- Zaman / durum -----------------------------------------------------------
    @property
    def time_s(self) -> float:
        return self.step_count * self.dt

    def subscribe(self, listener: EventListener) -> None:
        self._listeners.append(listener)

    def log_event(self, event_type: EventType, description: str,
                  aircraft_id: Optional[str] = None,
                  command_id: Optional[int] = None) -> Event:
        event = Event(self.time_s, event_type, description, aircraft_id, command_id)
        self.events.append(event)
        for listener in self._listeners:
            listener(event)
        return event

    # -- Kurulum -----------------------------------------------------------------
    def add_aircraft(self, ac: Aircraft) -> None:
        if ac.aircraft_id in self.aircraft:
            raise ValueError(f"Aynı kimlikli uçak zaten var: {ac.aircraft_id}")
        self.aircraft[ac.aircraft_id] = ac
        if self.step_count == 0:
            self._initial_aircraft[ac.aircraft_id] = copy.deepcopy(ac)
        self.log_event(EventType.AIRCRAFT_ADDED, f"{ac.aircraft_id} eklendi", ac.aircraft_id)

    def schedule_command(self, scheduled: ScheduledCommand) -> None:
        self._scheduled.append(scheduled)
        self._scheduled.sort(key=lambda s: s.time_s)

    # -- Kontrol -----------------------------------------------------------------
    def start(self) -> None:
        if self.state is SimState.RUNNING:
            return
        kind = EventType.SIM_RESUMED if self.state is SimState.PAUSED else EventType.SIM_STARTED
        self.state = SimState.RUNNING
        self.log_event(kind, "Simülasyon başlatıldı" if kind is EventType.SIM_STARTED
                       else "Simülasyon devam ediyor")

    def pause(self) -> None:
        if self.state is SimState.RUNNING:
            self.state = SimState.PAUSED
            self.log_event(EventType.SIM_PAUSED, "Simülasyon duraklatıldı")

    def resume(self) -> None:
        if self.state is SimState.PAUSED:
            self.start()

    def reset(self) -> None:
        """Başlangıç durumuna döner; olay/komut geçmişi temizlenir."""
        self.state = SimState.STOPPED
        self.step_count = 0
        self._accumulator = 0.0
        self.aircraft = {k: copy.deepcopy(v) for k, v in self._initial_aircraft.items()}
        self.detector.reset()
        self.events.clear()
        self.commands.clear()
        self._scheduled_index = 0
        self._next_command_id = 1
        self.log_event(EventType.SIM_RESET, "Simülasyon sıfırlandı")

    def set_time_multiplier(self, multiplier: float) -> None:
        if not math.isfinite(multiplier) or multiplier <= 0:
            raise ValueError("Zaman çarpanı pozitif olmalıdır")
        self.time_multiplier = multiplier

    # -- Komutlar ------------------------------------------------------------------
    def submit_command(self, command_type: CommandType, aircraft_id: Optional[str] = None,
                       value: Any = None) -> Command:
        """Komutu doğrular ve uygular. Hata durumunda istisna fırlatmaz;
        komut REJECTED olarak döner ve olay kaydına yazılır."""
        cmd = Command(self._next_command_id, command_type, aircraft_id, value,
                      created_time_s=self.time_s)
        self._next_command_id += 1
        self.commands.append(cmd)
        try:
            cmd.message = self._execute(command_type, aircraft_id, value)
            cmd.status = CommandStatus.APPLIED
            cmd.applied_time_s = self.time_s
            if command_type in AIRCRAFT_COMMANDS:
                self.log_event(EventType.COMMAND_APPLIED,
                               f"{command_type.value} {aircraft_id}: {cmd.message}",
                               aircraft_id, cmd.command_id)
        except (CommandValidationError, KeyError, ValueError) as exc:
            cmd.status = CommandStatus.REJECTED
            cmd.message = exc.args[0] if exc.args else str(exc)
            self.log_event(EventType.COMMAND_REJECTED,
                           f"{command_type.value} {aircraft_id or ''} reddedildi: {cmd.message}",
                           aircraft_id, cmd.command_id)
        return cmd

    def _execute(self, command_type: CommandType, aircraft_id: Optional[str], value: Any) -> str:
        if command_type is CommandType.PAUSE_SIMULATION:
            self.pause()
            return "duraklatıldı"
        if command_type is CommandType.RESUME_SIMULATION:
            self.resume()
            return "devam ediyor"
        if command_type is CommandType.RESET_SIMULATION:
            self.reset()
            return "sıfırlandı"
        ac = self.aircraft.get(aircraft_id) if aircraft_id else None
        if ac is None:
            raise CommandValidationError(f"Bilinmeyen uçak: {aircraft_id}")
        return apply_aircraft_command(command_type, ac, value)

    def _run_scheduled(self) -> None:
        while (self._scheduled_index < len(self._scheduled)
               and self._scheduled[self._scheduled_index].time_s <= self.time_s + 1e-9):
            sc = self._scheduled[self._scheduled_index]
            self._scheduled_index += 1
            self.submit_command(sc.command_type, sc.aircraft_id, sc.value)

    # -- İlerleme --------------------------------------------------------------------
    def step(self) -> None:
        """Duruma bakmadan tek bir sabit zaman adımı ilerletir (test/headless için)."""
        self._run_scheduled()
        for ac in self.aircraft.values():
            for wp in update_route_guidance(ac):
                self.log_event(EventType.WAYPOINT_REACHED,
                               f"{ac.aircraft_id} {wp.waypoint_id} noktasına ulaştı",
                               ac.aircraft_id)
            step_aircraft(ac, self.dt)
        self.step_count += 1

        every = max(1, round(self.trail_interval_s / self.dt))
        if self.step_count % every == 0:
            for ac in self.aircraft.values():
                ac.trail.append((ac.x, ac.y))

        for change in self.detector.evaluate(self.aircraft.values(), self.time_s):
            self._log_alert_change(change)

    def run_for(self, duration_s: float) -> None:
        """Başsız (headless) çalıştırma: durumdan bağımsız ``duration_s`` ilerler."""
        for _ in range(int(round(duration_s / self.dt))):
            self.step()

    def advance(self, real_dt: float) -> int:
        """Arayüz döngüsü: yalnızca RUNNING iken, zaman çarpanıyla adım üretir."""
        if self.state is not SimState.RUNNING or real_dt <= 0:
            return 0
        self._accumulator += real_dt * self.time_multiplier
        steps = 0
        while self._accumulator >= self.dt - 1e-12 and steps < self.MAX_STEPS_PER_ADVANCE:
            self.step()
            self._accumulator -= self.dt
            steps += 1
        if steps == self.MAX_STEPS_PER_ADVANCE:
            self._accumulator = 0.0
        return steps

    def _log_alert_change(self, change) -> None:
        alert = change.alert
        a, b = alert.aircraft_ids
        pair = f"{a}/{b}"
        if change.kind is AlertChangeKind.RAISED:
            self.log_event(EventType.ALERT_RAISED,
                           f"[{alert.severity.label}] {alert.describe()}", a)
        elif change.kind is AlertChangeKind.CHANGED:
            self.log_event(EventType.ALERT_CHANGED,
                           f"{pair}: {change.previous_severity.label} -> {alert.severity.label}", a)
        else:
            self.log_event(EventType.ALERT_RESOLVED, f"{pair}: uyarı çözüldü", a)
