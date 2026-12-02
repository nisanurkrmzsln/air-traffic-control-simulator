"""Senaryo dosyalarını (JSON) okuma ve Simulation nesnesine dönüştürme."""
from __future__ import annotations

import json
from pathlib import Path
import random
from tempfile import NamedTemporaryFile
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional

from src.core.simulation import ScheduledCommand, Simulation
from src.models.aircraft import Aircraft, FlightState
from src.models.airport import Airport, Runway
from src.models.airspace import RestrictedArea
from src.models.command import CommandType
from src.models.waypoint import Waypoint
from src.models.weather import WeatherCell, WeatherSeverity
from src.safety.conflict_detection import DetectorConfig
from src.safety.separation import SeparationMinima

DEFAULT_SCENARIO_DIR = Path(__file__).resolve().parents[2] / "data" / "scenarios"

_PERFORMANCE_KEYS = (
    "target_heading_deg", "target_altitude_ft", "target_speed_kt", "vertical_speed_fpm",
    "holding_timer_s", "holding_waypoint_id", "fuel_burn_rate_kg_s",
    "aircraft_type", "min_speed_kt", "max_speed_kt", "max_altitude_ft",
    "max_turn_rate_deg_s", "acceleration_kt_s", "climb_rate_fpm", "descent_rate_fpm",
    "squawk_code", "emergency", "fuel_kg", "destination_airport", "assigned_runway_id",
)


class ScenarioError(ValueError):
    """Senaryo dosyası geçersiz."""


@dataclass
class Scenario:
    scenario_id: str
    name: str
    description: str = ""
    dt: float = 1.0
    seed: Optional[int] = None
    duration_s: float = 600.0
    separation: Dict[str, float] = field(default_factory=dict)
    horizon_s: Optional[float] = None
    aircraft: List[Dict[str, Any]] = field(default_factory=list)
    waypoints: List[Dict[str, Any]] = field(default_factory=list)
    commands: List[Dict[str, Any]] = field(default_factory=list)
    airports: List[Dict[str, Any]] = field(default_factory=list)
    weather: List[Dict[str, Any]] = field(default_factory=list)
    restricted_areas: List[Dict[str, Any]] = field(default_factory=list)
    wind: Dict[str, float] = field(default_factory=dict)
    random_traffic: Optional[Dict[str, Any]] = None
    expected: str = ""

    def build_simulation(self, seed: Optional[int] = None) -> Simulation:
        """Senaryodan başlangıç durumunda bir Simulation üretir."""
        seed = self.seed if seed is None else seed
        kwargs: Dict[str, Any] = {}
        if self.separation:
            kwargs["minima"] = SeparationMinima(**self.separation)
        if self.horizon_s is not None:
            kwargs["horizon_s"] = self.horizon_s
        try:
            sim = Simulation(dt=self.dt, seed=seed, detector_config=DetectorConfig(**kwargs))
            sim.map_waypoints = [_parse_waypoint(w) for w in self.waypoints]

            # Rüzgar
            sim.wind_vx_kt = float(self.wind.get("vx_kt", 0.0))
            sim.wind_vy_kt = float(self.wind.get("vy_kt", 0.0))

            # Havaalanları
            for apt_spec in self.airports:
                sim.add_airport(_parse_airport(apt_spec))

            # Fırtına hücreleri
            for w_spec in self.weather:
                sim.add_weather_cell(_parse_weather(w_spec))

            # Yasak bölgeler
            for r_spec in self.restricted_areas:
                sim.add_restricted_area(_parse_restricted_area(r_spec))

            # Uçaklar
            for spec in self.aircraft:
                sim.add_aircraft(_parse_aircraft(spec))
            if self.random_traffic:
                for ac in _generate_traffic(self.random_traffic, seed):
                    sim.add_aircraft(ac)
            for spec in self.commands:
                sim.schedule_command(_parse_command(spec))
        except (KeyError, TypeError, ValueError) as exc:
            raise ScenarioError(f"{self.scenario_id}: {exc}") from exc
        return sim


def _parse_waypoint(spec: Dict[str, Any]) -> Waypoint:
    return Waypoint(spec["id"], float(spec["x"]), float(spec["y"]), spec.get("altitude_ft"))


def _parse_aircraft(spec: Dict[str, Any]) -> Aircraft:
    extra = {k: spec[k] for k in _PERFORMANCE_KEYS if k in spec}
    route = [_parse_waypoint(w) for w in spec.get("route", [])]
    flight_state = FlightState(spec["flight_state"]) if "flight_state" in spec else FlightState.CRUISE
    return Aircraft(
        aircraft_id=spec["id"], x=float(spec["x"]), y=float(spec["y"]),
        altitude_ft=float(spec["altitude_ft"]), speed_kt=float(spec["speed_kt"]),
        heading_deg=float(spec["heading_deg"]), flight_state=flight_state,
        route=route, **extra,
    )


def _parse_airport(spec: Dict[str, Any]) -> Airport:
    runways = []
    for r in spec.get("runways", []):
        runways.append(Runway(
            runway_id=r["id"],
            start_x=float(r["start_x"]),
            start_y=float(r["start_y"]),
            end_x=float(r["end_x"]),
            end_y=float(r["end_y"]),
            elevation_ft=float(r.get("elevation_ft", 0.0)),
            ils_frequency_mhz=float(r.get("ils_frequency_mhz", 110.3)),
            glideslope_deg=float(r.get("glideslope_deg", 3.0)),
            ils_cone_length_nm=float(r.get("ils_cone_length_nm", 12.0)),
        ))
    return Airport(
        icao_code=spec["icao"],
        name=spec.get("name", spec["icao"]),
        x=float(spec["x"]),
        y=float(spec["y"]),
        elevation_ft=float(spec.get("elevation_ft", 0.0)),
        runways=runways,
    )


def _parse_weather(spec: Dict[str, Any]) -> WeatherCell:
    sev = WeatherSeverity(spec.get("severity", "SEVERE"))
    return WeatherCell(
        cell_id=spec["id"],
        center_x=float(spec["x"]),
        center_y=float(spec["y"]),
        radius_nm=float(spec["radius_nm"]),
        severity=sev,
        top_altitude_ft=float(spec.get("top_altitude_ft", 38000.0)),
        drift_vx_kt=float(spec.get("drift_vx_kt", 0.0)),
        drift_vy_kt=float(spec.get("drift_vy_kt", 0.0)),
    )


def _parse_restricted_area(spec: Dict[str, Any]) -> RestrictedArea:
    polygon = [(float(p[0]), float(p[1])) for p in spec.get("polygon", [])]
    return RestrictedArea(
        area_id=spec["id"],
        name=spec.get("name", spec["id"]),
        polygon=polygon,
        lower_altitude_ft=float(spec.get("lower_alt_ft", 0.0)),
        upper_altitude_ft=float(spec.get("upper_alt_ft", 50000.0)),
    )


def _parse_command(spec: Dict[str, Any]) -> ScheduledCommand:
    value = spec.get("value")
    if spec["command_type"] == CommandType.ASSIGN_ROUTE.value:
        value = [_parse_waypoint(w) for w in value]
    return ScheduledCommand(float(spec["time_s"]), CommandType(spec["command_type"]),
                            spec.get("aircraft_id"), value)


def _generate_traffic(cfg: Dict[str, Any], seed: Optional[int]) -> List[Aircraft]:
    """Seed'e bağlı, tekrarlanabilir rastgele trafik üretir."""
    rng = random.Random(seed)
    count = int(cfg["count"])
    area = float(cfg.get("area_nm", 50.0))
    alt_lo, alt_hi = cfg.get("altitude_range_ft", [20000, 38000])
    spd_lo, spd_hi = cfg.get("speed_range_kt", [250, 450])
    prefix = cfg.get("prefix", "SIM")
    types = ["B738", "A320", "B77W"]
    traffic = []
    for i in range(1, count + 1):
        ac_type = rng.choice(types)
        traffic.append(Aircraft(
            aircraft_id=f"{prefix}{i:03d}",
            aircraft_type=ac_type,
            x=round(rng.uniform(-area, area), 2), y=round(rng.uniform(-area, area), 2),
            altitude_ft=float(rng.randrange(int(alt_lo), int(alt_hi) + 1, 1000)),
            speed_kt=float(rng.randrange(int(spd_lo), int(spd_hi) + 1, 10)),
            heading_deg=float(rng.randrange(0, 360, 5)),
            squawk_code=f"{rng.randint(1, 7)}{rng.randint(0, 7)}{rng.randint(0, 7)}{rng.randint(0, 7)}",
        ))
    return traffic


def load_scenario(path: str | Path) -> Scenario:
    path = Path(path)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ScenarioError(f"{path.name} okunamadı: {exc}") from exc
    try:
        return Scenario(
            scenario_id=data["id"], name=data["name"],
            description=data.get("description", ""), dt=float(data.get("dt", 1.0)),
            seed=data.get("seed"), duration_s=float(data.get("duration_s", 600.0)),
            separation=data.get("separation", {}), horizon_s=data.get("horizon_s"),
            aircraft=data.get("aircraft", []), waypoints=data.get("waypoints", []),
            commands=data.get("commands", []),
            airports=data.get("airports", []),
            weather=data.get("weather", []),
            restricted_areas=data.get("restricted_areas", []),
            wind=data.get("wind", {}),
            random_traffic=data.get("random_traffic"),
            expected=data.get("expected", ""),
        )
    except KeyError as exc:
        raise ScenarioError(f"{path.name}: eksik alan {exc}") from exc


def save_scenario(path: Path, source: Scenario, sim: Simulation) -> None:
    """Radardaki düzeni yeni bir senaryonun başlangıç durumu olarak kaydeder."""
    data = asdict(source)
    del data["scenario_id"]
    data.update(id=path.stem, name=path.stem, description="", expected="",
                random_traffic=None, aircraft=[], commands=[])
    for ac in sim.aircraft.values():
        spec = {key: getattr(ac, key) for key in _PERFORMANCE_KEYS}
        spec.update(id=ac.aircraft_id, x=ac.x, y=ac.y, altitude_ft=ac.altitude_ft,
                    speed_kt=ac.speed_kt, heading_deg=ac.heading_deg,
                    flight_state=ac.flight_state, route=[_waypoint_data(w) for w in ac.route])
        data["aircraft"].append(spec)

    for command in sim.pending_commands:
        value = command.value
        if command.command_type == CommandType.ASSIGN_ROUTE:
            value = [_waypoint_data(w) for w in value]
        data["commands"].append(dict(time_s=max(0, command.time_s - sim.time_s),
                                     command_type=command.command_type, value=value,
                                     aircraft_id=command.aircraft_id))

    for spec, cell in zip(data["weather"], sim.weather_cells):
        spec.update(x=cell.center_x, y=cell.center_y)

    content = json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    with NamedTemporaryFile(dir=path.parent, delete=False) as temp:
        temporary = Path(temp.name)
    try:
        temporary.write_text(content, encoding="utf-8")
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def _waypoint_data(w: Waypoint) -> dict:
    return dict(id=w.waypoint_id, x=w.x, y=w.y, altitude_ft=w.altitude_ft)


def list_scenarios(directory: str | Path = DEFAULT_SCENARIO_DIR) -> List[Path]:
    return sorted(Path(directory).glob("*.json"))
