"""Simülasyon yöneticisi (Gelişmiş ATC Motoru).

Arayüzden bağımsızdır: ``step()`` sabit ``dt`` ile bir adım ilerletir,
``advance(real_dt)`` ise arayüzün gerçek zamanlı çizim döngüsünü simülasyon
adımlarına çevirir. Havaalanları, ILS yaklaşma, hava durumu, yasak bölgeler,
otomatik çözüm önerileri ve kontrolör skor takibini içerir.
"""
from __future__ import annotations

import copy
import math
from dataclasses import dataclass
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Set

from src.core.commands import CommandValidationError, apply_aircraft_command
from src.core.motion import step_aircraft
from src.core.units import bearing_deg
from src.models.aircraft import Aircraft, FlightState
from src.models.airport import Airport, Runway
from src.models.airspace import RestrictedArea
from src.models.command import AIRCRAFT_COMMANDS, Command, CommandStatus, CommandType
from src.models.event import Event, EventType
from src.models.waypoint import Waypoint
from src.models.weather import WeatherCell
from src.navigation.route_planner import update_route_guidance
from src.safety.advisory import ConflictAdvisory, find_resolution_advisory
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

        # Gelişmiş Hava Sahası Varlıkları
        self.airports: Dict[str, Airport] = {}
        self._initial_weather_cells: List[WeatherCell] = []
        self.weather_cells: List[WeatherCell] = []
        self.restricted_areas: List[RestrictedArea] = []
        self.wind_vx_kt: float = 0.0
        self.wind_vy_kt: float = 0.0

        # İstatistikler ve ATC Skor Takibi
        self.total_aircraft_handled = 0
        self.successful_landings = 0
        self.separation_violations = 0
        self._warned_weather_pairs: Set[tuple[str, str]] = set()
        self._warned_airspace_pairs: Set[tuple[str, str]] = set()
        self._warned_emergency_ids: Set[str] = set()

        self._accumulator = 0.0
        self._listeners: List[EventListener] = []
        self._initial_aircraft: Dict[str, Aircraft] = {}
        self._scheduled: List[ScheduledCommand] = []
        self._scheduled_index = 0
        self._next_command_id = 1

    # -- Zaman / durum / skor ---------------------------------------------------
    @property
    def time_s(self) -> float:
        return self.step_count * self.dt

    @property
    def safety_score(self) -> float:
        """100 üzerinden ATC güvenlik ve operasyonel başarı puanı."""
        penalty = self.separation_violations * 15.0
        bonus = self.successful_landings * 10.0
        return max(0.0, min(100.0, 100.0 - penalty + bonus))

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
        self.total_aircraft_handled += 1
        if self.step_count == 0:
            self._initial_aircraft[ac.aircraft_id] = copy.deepcopy(ac)
        self.log_event(EventType.AIRCRAFT_ADDED, f"{ac.aircraft_id} eklendi", ac.aircraft_id)

    def add_airport(self, airport: Airport) -> None:
        self.airports[airport.icao_code] = airport

    def add_weather_cell(self, cell: WeatherCell) -> None:
        self.weather_cells.append(cell)
        self._initial_weather_cells.append(copy.deepcopy(cell))

    def add_restricted_area(self, area: RestrictedArea) -> None:
        self.restricted_areas.append(area)

    @property
    def pending_commands(self) -> List[ScheduledCommand]:
        return self._scheduled[self._scheduled_index:]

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
        self.weather_cells = copy.deepcopy(self._initial_weather_cells)
        self.detector.reset()
        self.events.clear()
        self.commands.clear()
        self._scheduled_index = 0
        self._next_command_id = 1
        self.total_aircraft_handled = len(self.aircraft)
        self.successful_landings = 0
        self.separation_violations = 0
        self._warned_weather_pairs.clear()
        self._warned_airspace_pairs.clear()
        self._warned_emergency_ids.clear()
        self.log_event(EventType.SIM_RESET, "Simülasyon sıfırlandı")

    def set_time_multiplier(self, multiplier: float) -> None:
        if not math.isfinite(multiplier) or multiplier <= 0:
            raise ValueError("Zaman çarpanı pozitif olmalıdır")
        self.time_multiplier = multiplier

    # -- Komutlar ------------------------------------------------------------------
    def submit_command(self, command_type: CommandType, aircraft_id: Optional[str] = None,
                       value: Any = None) -> Command:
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
        if command_type is CommandType.SPAWN_AIRCRAFT:
            if isinstance(value, Aircraft):
                self.add_aircraft(value)
                return f"{value.aircraft_id} sahaya fırlatıldı"
            raise CommandValidationError("SPAWN_AIRCRAFT için Aircraft nesnesi gereklidir")

        ac = self.aircraft.get(aircraft_id) if aircraft_id else None
        if ac is None:
            raise CommandValidationError(f"Bilinmeyen uçak: {aircraft_id}")
        if command_type is CommandType.REMOVE_AIRCRAFT:
            self._remove_aircraft(ac.aircraft_id)
            return f"{ac.aircraft_id} hava sahasından kaldırıldı"
        return apply_aircraft_command(command_type, ac, value)

    def _remove_aircraft(self, aircraft_id: str) -> None:
        del self.aircraft[aircraft_id]
        self._initial_aircraft.pop(aircraft_id, None)
        completed = self._scheduled[:self._scheduled_index]
        self._scheduled_index = sum(c.aircraft_id != aircraft_id for c in completed)
        self._scheduled = [c for c in self._scheduled if c.aircraft_id != aircraft_id]
        self._warned_emergency_ids.discard(aircraft_id)
        for pairs in (self._warned_weather_pairs, self._warned_airspace_pairs):
            pairs.difference_update({pair for pair in pairs if pair[0] == aircraft_id})
        for change in self.detector.remove_aircraft(aircraft_id, self.time_s):
            self._log_alert_change(change)
        self.log_event(EventType.AIRCRAFT_REMOVED, f"{aircraft_id} kaldırıldı", aircraft_id)

    def _run_scheduled(self) -> None:
        while (self._scheduled_index < len(self._scheduled)
               and self._scheduled[self._scheduled_index].time_s <= self.time_s + 1e-9):
            sc = self._scheduled[self._scheduled_index]
            self._scheduled_index += 1
            self.submit_command(sc.command_type, sc.aircraft_id, sc.value)

    # -- İlerleme & Fizik Döngüsü ----------------------------------------------------
    def step(self) -> None:
        """Duruma bakmadan tek bir sabit zaman adımı ilerletir (test/headless için)."""
        self._run_scheduled()

        # 1. Dinamik hava durumu hücrelerini sürükle
        for cell in self.weather_cells:
            cell.step(self.dt)

        # 2. Uçakları güncelle
        for ac in list(self.aircraft.values()):
            # Waypoint rotası takibi
            if ac.route:
                for wp in update_route_guidance(ac):
                    self.log_event(EventType.WAYPOINT_REACHED,
                                   f"{ac.aircraft_id} {wp.waypoint_id} noktasına ulaştı",
                                   ac.aircraft_id)

            # ILS Yaklaşma ve İniş Mekaniği
            self._process_approach_and_landing(ac)

            # Fiziksel hareket adımı (rüzgar dahil)
            step_aircraft(ac, self.dt, self.wind_vx_kt, self.wind_vy_kt)

            # Acil durum kontrolü
            if ac.emergency and ac.aircraft_id not in self._warned_emergency_ids:
                self._warned_emergency_ids.add(ac.aircraft_id)
                self.log_event(EventType.EMERGENCY_DECLARED,
                               f"{ac.aircraft_id} ACİL DURUM: {ac.emergency} (Squawk {ac.squawk_code})",
                               ac.aircraft_id)

            # Fırtına / Hava durumu tehlikesi kontrolü
            self._check_weather_hazards(ac)

            # Yasak hava sahası ihlali kontrolü
            self._check_airspace_violations(ac)

        self.step_count += 1

        # Radar izi (trail)
        every = max(1, round(self.trail_interval_s / self.dt))
        if self.step_count % every == 0:
            for ac in self.aircraft.values():
                if ac.flight_state is not FlightState.LANDED:
                    ac.trail.append((ac.x, ac.y))

        # Çatışma / Ayrım analizi
        for change in self.detector.evaluate(self.aircraft.values(), self.time_s):
            self._log_alert_change(change)

    def _process_approach_and_landing(self, ac: Aircraft) -> None:
        """Piste tahsis edilmiş uçakların yaklaşma ve teker koyma kontrolü."""
        if ac.flight_state is not FlightState.APPROACH or not ac.assigned_runway_id:
            return

        runway: Optional[Runway] = None
        for apt in self.airports.values():
            r = apt.find_runway(ac.assigned_runway_id)
            if r:
                runway = r
                break

        if not runway:
            return

        # Pist başına olan mesafe
        dist = math.hypot(ac.x - runway.start_x, ac.y - runway.start_y)

        # İniş tamamlandı mı? (Touchdown: piste 0.4 NM mesafe ve pist irtifasına yakın)
        if dist <= 0.4 and abs(ac.altitude_ft - runway.elevation_ft) <= 250.0:
            ac.flight_state = FlightState.LANDED
            ac.altitude_ft = runway.elevation_ft
            ac.speed_kt = 0.0
            ac.target_speed_kt = 0.0
            ac.x, ac.y = runway.start_x, runway.start_y
            self.successful_landings += 1
            self.log_event(EventType.AIRCRAFT_LANDED,
                           f"{ac.aircraft_id} Pist {runway.runway_id} üzerine başarıyla indi!",
                           ac.aircraft_id)
            return

        # Süzülüş hattı (glideslope & localizer) rehberliği
        captured, lat_err, vert_err = runway.is_in_ils_capture(ac.x, ac.y, ac.altitude_ft)
        if captured or dist <= runway.ils_cone_length_nm:
            # Uçağın burnunu pist doğrultusuna ve süzülüş açısına yönlendir
            ac.target_heading_deg = runway.heading_deg
            ideal_alt = runway.elevation_ft + (dist * 6076.12 * math.tan(math.radians(runway.glideslope_deg)))
            ac.target_altitude_ft = max(runway.elevation_ft, ideal_alt)
            # İniş yaklaşma hızı (140-160 kt)
            ac.target_speed_kt = max(ac.min_speed_kt + 10.0, min(160.0, ac.speed_kt))

    def _check_weather_hazards(self, ac: Aircraft) -> None:
        if ac.flight_state is FlightState.LANDED:
            return
        for cell in self.weather_cells:
            if cell.contains(ac.x, ac.y, ac.altitude_ft):
                key = (ac.aircraft_id, cell.cell_id)
                if key not in self._warned_weather_pairs:
                    self._warned_weather_pairs.add(key)
                    self.log_event(EventType.WEATHER_TURBULENCE,
                                   f"{ac.aircraft_id} {cell.cell_id} fırtına hücresi içinde şiddetli türbülansa girdi!",
                                   ac.aircraft_id)

    def _check_airspace_violations(self, ac: Aircraft) -> None:
        if ac.flight_state is FlightState.LANDED:
            return
        for area in self.restricted_areas:
            if area.contains(ac.x, ac.y, ac.altitude_ft):
                key = (ac.aircraft_id, area.area_id)
                if key not in self._warned_airspace_pairs:
                    self._warned_airspace_pairs.add(key)
                    self.log_event(EventType.AIRSPACE_VIOLATION,
                                   f"{ac.aircraft_id} {area.name} ({area.area_id}) yasak hava sahasını ihlal etti!",
                                   ac.aircraft_id)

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
            self.separation_violations += 1
            self.log_event(EventType.ALERT_RAISED,
                           f"[{alert.severity.label}] {alert.describe()}", a)
        elif change.kind is AlertChangeKind.CHANGED:
            self.log_event(EventType.ALERT_CHANGED,
                           f"{pair}: {change.previous_severity.label} -> {alert.severity.label}", a)
        else:
            self.log_event(EventType.ALERT_RESOLVED, f"{pair}: uyarı çözüldü", a)

    def get_active_advisories(self) -> List[ConflictAdvisory]:
        """Tüm aktif çatışmalar için üretilen çözüm önerilerini listeler."""
        advisories: List[ConflictAdvisory] = []
        for alert in self.detector.active_alerts:
            a = self.aircraft.get(alert.aircraft_ids[0])
            b = self.aircraft.get(alert.aircraft_ids[1])
            if a and b:
                adv = find_resolution_advisory(a, b, self.detector.config.minima, self.detector.config.horizon_s)
                if adv:
                    advisories.append(adv)
        return advisories
