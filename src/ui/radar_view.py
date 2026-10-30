"""2B radar görünümü (yalnızca çizer ve uçak seçimi bildirir)."""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QWidget

from src.core.simulation import Simulation
from src.models.alert import AlertSeverity
from src.models.aircraft import Aircraft, FlightState

BG = QColor(8, 22, 16)
GRID = QColor(30, 90, 60)
NORMAL = QColor(80, 230, 120)
SEVERITY_COLORS = {
    AlertSeverity.INFO: QColor(90, 190, 255),
    AlertSeverity.WARNING: QColor(255, 200, 40),
    AlertSeverity.CRITICAL: QColor(255, 70, 60),
}


class RadarView(QWidget):
    aircraft_selected = Signal(str)  # boş string = seçim kalktı

    def __init__(self, simulation: Simulation, parent=None) -> None:
        super().__init__(parent)
        self.simulation = simulation
        self.range_nm = 50.0
        self.selected_id: str = ""
        self.setMinimumSize(520, 520)
        self.setMouseTracking(False)

    # -- Dışarıdan kontrol ---------------------------------------------------------
    def set_simulation(self, simulation: Simulation) -> None:
        self.simulation = simulation
        self.selected_id = ""
        self.update()

    def set_selected(self, aircraft_id: str) -> None:
        self.selected_id = aircraft_id
        self.update()

    # -- Koordinat dönüşümü ----------------------------------------------------------
    @property
    def _scale(self) -> float:
        return min(self.width(), self.height()) / (2.0 * self.range_nm)

    def to_screen(self, x: float, y: float) -> QPointF:
        s = self._scale
        return QPointF(self.width() / 2 + x * s, self.height() / 2 - y * s)

    # -- Etkileşim ------------------------------------------------------------------
    def mousePressEvent(self, event) -> None:
        pos = event.position()
        best, best_d = "", 18.0
        for ac in self.simulation.aircraft.values():
            p = self.to_screen(ac.x, ac.y)
            d = math.hypot(p.x() - pos.x(), p.y() - pos.y())
            if d < best_d:
                best, best_d = ac.aircraft_id, d
        self.selected_id = best
        self.aircraft_selected.emit(best)
        self.update()

    def wheelEvent(self, event) -> None:
        factor = 0.9 if event.angleDelta().y() > 0 else 1.1
        self.range_nm = max(15.0, min(250.0, self.range_nm * factor))
        self.update()

    # -- Çizim ----------------------------------------------------------------------
    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), BG)
        self._draw_grid(p)
        self._draw_waypoints(p)
        self._draw_alert_links(p)
        severities = self.simulation.detector.severity_by_aircraft()
        for ac in self.simulation.aircraft.values():
            self._draw_aircraft(p, ac, severities.get(ac.aircraft_id))
        p.end()

    def _draw_grid(self, p: QPainter) -> None:
        step = next(s for s in (1, 2, 5, 10, 20, 50, 100) if self.range_nm / s <= 6)
        c = self.to_screen(0, 0)
        p.setFont(QFont("monospace", 8))
        n = int(self.range_nm * 1.5 // step) + 1
        for i in range(1, n + 1):
            r = i * step * self._scale
            p.setPen(QPen(GRID, 1))
            p.drawEllipse(c, r, r)
            p.setPen(GRID.lighter(150))
            p.drawText(QPointF(c.x() + 3, c.y() - r - 2), f"{i * step} NM")
        p.setPen(QPen(GRID, 1, Qt.DashLine))
        p.drawLine(QPointF(0, c.y()), QPointF(self.width(), c.y()))
        p.drawLine(QPointF(c.x(), 0), QPointF(c.x(), self.height()))
        p.setPen(GRID.lighter(170))
        p.drawText(QPointF(c.x() + 4, 14), "N")

    def _draw_waypoints(self, p: QPainter) -> None:
        sim = self.simulation
        seen = {w.waypoint_id: w for w in sim.map_waypoints}
        selected = sim.aircraft.get(self.selected_id)
        if selected:
            for w in selected.route:
                seen[w.waypoint_id] = w
        p.setFont(QFont("monospace", 8))
        for w in seen.values():
            pt = self.to_screen(w.x, w.y)
            tri = QPolygonF([QPointF(pt.x(), pt.y() - 5), QPointF(pt.x() + 5, pt.y() + 4),
                             QPointF(pt.x() - 5, pt.y() + 4)])
            p.setPen(QPen(QColor(170, 140, 255), 1))
            p.setBrush(Qt.NoBrush)
            p.drawPolygon(tri)
            p.drawText(QPointF(pt.x() + 8, pt.y() + 4), w.waypoint_id)
        if selected and selected.route:
            p.setPen(QPen(QColor(170, 140, 255, 150), 1, Qt.DotLine))
            prev = self.to_screen(selected.x, selected.y)
            for w in selected.route:
                nxt = self.to_screen(w.x, w.y)
                p.drawLine(prev, nxt)
                prev = nxt

    def _draw_alert_links(self, p: QPainter) -> None:
        for alert in self.simulation.detector.active_alerts:
            a = self.simulation.aircraft.get(alert.aircraft_ids[0])
            b = self.simulation.aircraft.get(alert.aircraft_ids[1])
            if a and b:
                color = SEVERITY_COLORS[alert.severity]
                p.setPen(QPen(color, 1, Qt.DashLine))
                p.drawLine(self.to_screen(a.x, a.y), self.to_screen(b.x, b.y))

    def _draw_aircraft(self, p: QPainter, ac: Aircraft, severity) -> None:
        color = SEVERITY_COLORS.get(severity, NORMAL)
        pt = self.to_screen(ac.x, ac.y)

        # İz
        p.setPen(Qt.NoPen)
        for i, (tx, ty) in enumerate(ac.trail):
            shade = QColor(color)
            shade.setAlpha(40 + int(120 * i / max(1, len(ac.trail))))
            p.setBrush(shade)
            tp = self.to_screen(tx, ty)
            p.drawEllipse(tp, 1.8, 1.8)

        # Yön vektörü (60 sn)
        rad = math.radians(ac.heading_deg)
        length = ac.speed_kt / 3600.0 * 60.0 * self._scale
        p.setPen(QPen(color, 1))
        p.drawLine(pt, QPointF(pt.x() + math.sin(rad) * length, pt.y() - math.cos(rad) * length))

        # Sembol
        p.save()
        p.translate(pt)
        p.rotate(ac.heading_deg)
        p.setBrush(color)
        p.setPen(QPen(color.darker(150), 1))
        p.drawPolygon(QPolygonF([QPointF(0, -8), QPointF(5, 6), QPointF(0, 3), QPointF(-5, 6)]))
        p.restore()

        # Seçili uçak: halka + ayrım dairesi
        if ac.aircraft_id == self.selected_id:
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor(255, 255, 255), 1.5))
            p.drawEllipse(pt, 13, 13)
            r = self.simulation.detector.config.minima.horizontal_nm * self._scale
            p.setPen(QPen(QColor(255, 255, 255, 90), 1, Qt.DashLine))
            p.drawEllipse(pt, r, r)

        # Etiket
        arrow = {FlightState.CLIMB: "↑", FlightState.DESCEND: "↓"}.get(ac.flight_state, " ")
        p.setFont(QFont("monospace", 8))
        p.setPen(color)
        p.drawText(QPointF(pt.x() + 12, pt.y() - 10), ac.aircraft_id)
        p.drawText(QPointF(pt.x() + 12, pt.y() + 2),
                   f"FL{ac.altitude_ft / 100:03.0f}{arrow} {ac.speed_kt:.0f}")
