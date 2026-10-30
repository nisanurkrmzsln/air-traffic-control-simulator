"""Waypoint takibi ve graf tabanlı rota planlama (Dijkstra / A*)."""
from __future__ import annotations

import heapq
import math
from typing import Dict, List, Optional, Tuple

from src.core.units import bearing_deg, velocity_components
from src.models.aircraft import Aircraft
from src.models.waypoint import Waypoint


def update_route_guidance(ac: Aircraft, arrival_radius_nm: float = 2.0) -> List[Waypoint]:
    """Rotadaki ilk waypoint'e yönelir; ulaşılanları listeden çıkarıp döndürür.

    Dönüş yarıçapı nedeniyle waypoint etrafında dönmeyi önlemek için, waypoint
    yakından *geçilmişse* (hız vektörü waypoint'ten uzaklaşıyorsa) de ulaşılmış sayılır.
    """
    reached: List[Waypoint] = []
    while ac.route:
        wp = ac.route[0]
        dx, dy = wp.x - ac.x, wp.y - ac.y
        dist = math.hypot(dx, dy)
        vx, vy = velocity_components(ac.speed_kt, ac.heading_deg)
        passed = dist <= arrival_radius_nm * 3 and (dx * vx + dy * vy) < 0
        if dist <= arrival_radius_nm or passed:
            reached.append(ac.route.pop(0))
            if wp.altitude_ft is not None:
                ac.target_altitude_ft = wp.altitude_ft
            continue
        ac.target_heading_deg = bearing_deg(ac.x, ac.y, wp.x, wp.y)
        break
    return reached


class RouteNotFoundError(ValueError):
    """Başlangıç ile hedef arasında yol bulunamadı."""


class RouteGraph:
    """Waypoint'ler ve izin verilen bağlantılardan oluşan yönsüz/yönlü graf."""

    def __init__(self) -> None:
        self._nodes: Dict[str, Waypoint] = {}
        self._edges: Dict[str, Dict[str, float]] = {}

    def add_waypoint(self, wp: Waypoint) -> None:
        self._nodes[wp.waypoint_id] = wp
        self._edges.setdefault(wp.waypoint_id, {})

    def connect(self, a: str, b: str, cost: Optional[float] = None,
                bidirectional: bool = True) -> None:
        for node in (a, b):
            if node not in self._nodes:
                raise KeyError(f"Bilinmeyen waypoint: {node}")
        if cost is None:
            cost = self._distance(a, b)
        if cost < 0:
            raise ValueError("Bağlantı maliyeti negatif olamaz")
        self._edges[a][b] = cost
        if bidirectional:
            self._edges[b][a] = cost

    def _distance(self, a: str, b: str) -> float:
        wa, wb = self._nodes[a], self._nodes[b]
        return math.hypot(wa.x - wb.x, wa.y - wb.y)

    def shortest_path(self, start: str, goal: str,
                      algorithm: str = "astar") -> Tuple[List[Waypoint], float]:
        """En düşük maliyetli yolu ve toplam maliyeti döndürür.

        ``algorithm``: "dijkstra" veya "astar" (Öklid mesafesi sezgisel olarak).
        """
        if algorithm not in ("dijkstra", "astar"):
            raise ValueError("algorithm 'dijkstra' veya 'astar' olmalıdır")
        for node in (start, goal):
            if node not in self._nodes:
                raise KeyError(f"Bilinmeyen waypoint: {node}")

        def h(n: str) -> float:
            return self._distance(n, goal) if algorithm == "astar" else 0.0

        best: Dict[str, float] = {start: 0.0}
        parent: Dict[str, str] = {}
        heap: List[Tuple[float, float, str]] = [(h(start), 0.0, start)]
        done: set[str] = set()
        while heap:
            _, g, node = heapq.heappop(heap)
            if node in done:
                continue
            done.add(node)
            if node == goal:
                path = [node]
                while path[-1] in parent:
                    path.append(parent[path[-1]])
                return [self._nodes[n] for n in reversed(path)], g
            for nxt, cost in self._edges[node].items():
                ng = g + cost
                if ng < best.get(nxt, math.inf):
                    best[nxt] = ng
                    parent[nxt] = node
                    heapq.heappush(heap, (ng + h(nxt), ng, nxt))
        raise RouteNotFoundError(f"{start} -> {goal} için yol bulunamadı")
