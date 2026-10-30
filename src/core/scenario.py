"""Senaryo dosyalarını (JSON) okuma ve Simulation nesnesine dönüştürme."""
from __future__ import annotations

import json
import random
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from src.core.simulation import ScheduledCommand, Simulation
from src.models.aircraft import Aircraft
from src.models.command import CommandType
from src.models.waypoint import Waypoint
from src.safety.conflict_detection import DetectorConfig
from src.safety.separation import SeparationMinima

DEFAULT_SCENARIO_DIR = Path(__file__).resolve().parents[2] / "data" / "scenarios"

_PERFORMANCE_KEYS = (
    "aircraft_type", "min_speed_kt", "max_speed_kt", "max_altitude_ft",
    "max_turn_rate_deg_s", "acceleration_kt_s", "climb_rate_fpm", "descent_rate_fpm",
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
    return Aircraft(
        aircraft_id=spec["id"], x=float(spec["x"]), y=float(spec["y"]),
        altitude_ft=float(spec["altitude_ft"]), speed_kt=float(spec["speed_kt"]),
        heading_deg=float(spec["heading_deg"]), route=route, **extra,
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
    traffic = []
    for i in range(1, count + 1):
        traffic.append(Aircraft(
            aircraft_id=f"{prefix}{i:03d}",
            x=round(rng.uniform(-area, area), 2), y=round(rng.uniform(-area, area), 2),
            altitude_ft=float(rng.randrange(int(alt_lo), int(alt_hi) + 1, 1000)),
            speed_kt=float(rng.randrange(int(spd_lo), int(spd_hi) + 1, 10)),
            heading_deg=float(rng.randrange(0, 360, 5)),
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
            commands=data.get("commands", []), random_traffic=data.get("random_traffic"),
            expected=data.get("expected", ""),
        )
    except KeyError as exc:
        raise ScenarioError(f"{path.name}: eksik alan {exc}") from exc


def list_scenarios(directory: str | Path = DEFAULT_SCENARIO_DIR) -> List[Path]:
    return sorted(Path(directory).glob("*.json"))
