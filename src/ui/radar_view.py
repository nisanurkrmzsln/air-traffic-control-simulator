"""2B Gelişmiş ATC Radar Görünümü (Eurocontrol / FAA Glassmorphic Console).

Uçakları, havaalanlarını, pistleri, ILS süzülüş konilerini, hava durumunu,
yasak bölgeleri, hız projeksiyon vektörlerini ve profesyonel uçak etiketlerini çizer.
"""
from __future__ import annotations

import math
import time
from typing import Optional

from PySide6.QtCore import QPointF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QLinearGradient, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QWidget

from src.core.simulation import Simulation
from src.models.aircraft import Aircraft, FlightState
from src.models.alert import AlertSeverity

BG_COLOR = QColor(6, 18, 25)
GRID_PEN = QColor(22, 65, 80, 180)
GRID_TEXT = QColor(60, 150, 175)
NORMAL_AC = QColor(50, 225, 130)
EMERGENCY_COLOR = QColor(255, 75, 75)

SEVERITY_COLORS = {
    AlertSeverity.INFO: QColor(80, 190, 255),
    AlertSeverity.WARNING: QColor(255, 195, 35),
    AlertSeverity.CRITICAL: QColor(255, 65, 65),
}


class RadarView(QWidget):
    aircraft_selected = Signal(str)  # Seçilen uçak kimliği

    def __init__(self, simulation: Simulation, parent=None) -> None:
        super().__init__(parent)
        self.simulation = simulation
        self.range_nm = 50.0
        self.selected_id: str = ""
        self.hovered_id: str = ""
        self.center_x_nm = 0.0
        self.center_y_nm = 0.0

        # Katman Görünürlük Ayarları
        self.show_grid = True
        self.show_waypoints = True
        self.show_airports = True
        self.show_weather = True
        self.show_airspace = True
        self.show_speed_vectors = True
        self.vector_minutes = 2.0
        self.show_trails = True
        self.show_data_blocks = True

        self.setMinimumSize(560, 560)
        self.setMouseTracking(True)

    def set_simulation(self, simulation: Simulation) -> None:
        self.simulation = simulation
        self.selected_id = ""
        self.hovered_id = ""
        self.update()

    def set_selected(self, aircraft_id: str) -> None:
        self.selected_id = aircraft_id
        self.update()

    # -- Koordinat Dönüşümleri --------------------------------------------------
    @property
    def _scale(self) -> float:
        return min(self.width(), self.height()) / (2.0 * self.range_nm)

    def to_screen(self, x: float, y: float) -> QPointF:
        s = self._scale
        cx = self.width() / 2.0 - self.center_x_nm * s
        cy = self.height() / 2.0 + self.center_y_nm * s
        return QPointF(cx + x * s, cy - y * s)

    # -- Etkileşim (Fare ve Tekerlek) -------------------------------------------
    def mousePressEvent(self, event) -> None:
        pos = event.position()
        best, best_d = "", 22.0
        for ac in self.simulation.aircraft.values():
            p = self.to_screen(ac.x, ac.y)
            d = math.hypot(p.x() - pos.x(), p.y() - pos.y())
            if d < best_d:
                best, best_d = ac.aircraft_id, d
        self.selected_id = best
        self.aircraft_selected.emit(best)
        self.update()

    def mouseMoveEvent(self, event) -> None:
        pos = event.position()
        best, best_d = "", 20.0
        for ac in self.simulation.aircraft.values():
            p = self.to_screen(ac.x, ac.y)
            d = math.hypot(p.x() - pos.x(), p.y() - pos.y())
            if d < best_d:
                best, best_d = ac.aircraft_id, d
        if best != self.hovered_id:
            self.hovered_id = best
            self.update()

    def wheelEvent(self, event) -> None:
        factor = 0.85 if event.angleDelta().y() > 0 else 1.15
        self.range_nm = max(10.0, min(300.0, self.range_nm * factor))
        self.update()

    # -- Çizim Ana Döngüsü -----------------------------------------------------
    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), BG_COLOR)

        if self.show_grid:
            self._draw_grid(p)
        if self.show_airspace:
            self._draw_restricted_areas(p)
        if self.show_weather:
            self._draw_weather_cells(p)
        if self.show_airports:
            self._draw_airports(p)
        if self.show_waypoints:
            self._draw_waypoints(p)

        self._draw_conflict_links(p)

        severities = self.simulation.detector.severity_by_aircraft()
        for ac in self.simulation.aircraft.values():
            self._draw_aircraft(p, ac, severities.get(ac.aircraft_id))

        self._draw_hud_info(p)
        p.end()

    # -- Katman Çizimleri -------------------------------------------------------
    def _draw_grid(self, p: QPainter) -> None:
        step = next(s for s in (2, 5, 10, 20, 50, 100) if self.range_nm / s <= 6)
        c = self.to_screen(0, 0)
        p.setFont(QFont("Consolas", 8))

        # Dairesel menzil halkaları
        n = int(self.range_nm * 1.6 // step) + 1
        for i in range(1, n + 1):
            r = i * step * self._scale
            p.setPen(QPen(GRID_PEN, 1, Qt.DotLine if i % 2 == 1 else Qt.SolidLine))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(c, r, r)
            p.setPen(GRID_TEXT)
            p.drawText(QPointF(c.x() + 4, c.y() - r + 12), f"{i * step} NM")

        # Asal eksenler
        p.setPen(QPen(GRID_PEN.lighter(130), 1, Qt.DashLine))
        p.drawLine(QPointF(0, c.y()), QPointF(self.width(), c.y()))
        p.drawLine(QPointF(c.x(), 0), QPointF(c.x(), self.height()))

        # Pusula Gülü (Compass Rose)
        p.setFont(QFont("Consolas", 9, QFont.Bold))
        p.setPen(QColor(80, 200, 220))
        p.drawText(QPointF(c.x() - 4, 18), "N 000°")
        p.drawText(QPointF(self.width() - 55, c.y() - 5), "E 090°")
        p.drawText(QPointF(c.x() - 4, self.height() - 10), "S 180°")
        p.drawText(QPointF(10, c.y() - 5), "W 270°")

    def _draw_airspace(self, p: QPainter) -> None:
        self._draw_restricted_areas(p)

    def _draw_restricted_areas(self, p: QPainter) -> None:
        p.setFont(QFont("Consolas", 8))
        for area in self.simulation.restricted_areas:
            if not area.polygon or not area.active:
                continue
            poly = QPolygonF([self.to_screen(x, y) for x, y in area.polygon])
            p.setPen(QPen(QColor(255, 60, 60, 160), 1.5, Qt.DashLine))
            p.setBrush(QBrush(QColor(255, 50, 50, 35)))
            p.drawPolygon(poly)
            # Etiket
            cx = sum(pt[0] for pt in area.polygon) / len(area.polygon)
            cy = sum(pt[1] for pt in area.polygon) / len(area.polygon)
            sp = self.to_screen(cx, cy)
            p.setPen(QColor(255, 120, 120))
            p.drawText(sp, f"⚠ {area.area_id}\n{area.name}")

    def _draw_weather_cells(self, p: QPainter) -> None:
        p.setFont(QFont("Consolas", 8))
        for cell in self.simulation.weather_cells:
            pt = self.to_screen(cell.center_x, cell.center_y)
            r = cell.radius_nm * self._scale

            # Fırtına çekirdeği gradyanı
            grad = QLinearGradient(pt.x() - r, pt.y() - r, pt.x() + r, pt.y() + r)
            grad.setColorAt(0.0, QColor(255, 80, 40, 80))
            grad.setColorAt(0.5, QColor(240, 180, 30, 65))
            grad.setColorAt(1.0, QColor(40, 160, 220, 40))

            p.setPen(QPen(QColor(255, 140, 40, 180), 1.5))
            p.setBrush(QBrush(grad))
            p.drawEllipse(pt, r, r)

            p.setPen(QColor(255, 200, 100))
            p.drawText(QPointF(pt.x() - 25, pt.y() + 4), f"⚡ {cell.cell_id}\nTOP FL{cell.top_altitude_ft/100:.0f}")

    def _draw_airports(self, p: QPainter) -> None:
        p.setFont(QFont("Consolas", 8, QFont.Bold))
        for apt in self.simulation.airports.values():
            apt_pt = self.to_screen(apt.x, apt.y)

            # Meydan sembolü
            p.setPen(QPen(QColor(90, 210, 255), 1.5))
            p.setBrush(QBrush(QColor(20, 70, 95)))
            p.drawRect(apt_pt.x() - 6, apt_pt.y() - 6, 12, 12)
            p.setPen(QColor(120, 230, 255))
            p.drawText(QPointF(apt_pt.x() + 9, apt_pt.y() - 8), f"✈ {apt.icao_code} ({apt.name})")

            # Pistler ve ILS konileri
            for rwy in apt.runways:
                p_start = self.to_screen(rwy.start_x, rwy.start_y)
                p_end = self.to_screen(rwy.end_x, rwy.end_y)

                # Pist çizgisi
                p.setPen(QPen(QColor(220, 240, 255), 2.5))
                p.drawLine(p_start, p_end)
                p.setPen(QColor(200, 225, 240))
                p.drawText(QPointF(p_start.x() + 4, p_start.y() + 12), rwy.runway_id)

                # ILS Yaklaşma Konisi
                cone_len = rwy.ils_cone_length_nm * self._scale
                opp_hdg = math.radians((rwy.heading_deg + 180.0) % 360.0)
                cone_tip = QPointF(
                    p_start.x() + math.sin(opp_hdg) * cone_len,
                    p_start.y() - math.cos(opp_hdg) * cone_len,
                )
                spread = math.radians(rwy.ils_cone_angle_deg)
                left_edge = QPointF(
                    p_start.x() + math.sin(opp_hdg - spread) * cone_len,
                    p_start.y() - math.cos(opp_hdg - spread) * cone_len,
                )
                right_edge = QPointF(
                    p_start.x() + math.sin(opp_hdg + spread) * cone_len,
                    p_start.y() - math.cos(opp_hdg + spread) * cone_len,
                )
                ils_poly = QPolygonF([p_start, left_edge, right_edge])
                p.setPen(QPen(QColor(60, 200, 140, 110), 1, Qt.DashLine))
                p.setBrush(QBrush(QColor(40, 180, 120, 18)))
                p.drawPolygon(ils_poly)

    def _draw_waypoints(self, p: QPainter) -> None:
        sim = self.simulation
        seen = {w.waypoint_id: w for w in sim.map_waypoints}
        selected = sim.aircraft.get(self.selected_id)
        if selected:
            for w in selected.route:
                seen[w.waypoint_id] = w

        p.setFont(QFont("Consolas", 8))
        for w in seen.values():
            pt = self.to_screen(w.x, w.y)
            tri = QPolygonF([
                QPointF(pt.x(), pt.y() - 6),
                QPointF(pt.x() + 5, pt.y() + 4),
                QPointF(pt.x() - 5, pt.y() + 4),
            ])
            p.setPen(QPen(QColor(180, 140, 255), 1.2))
            p.setBrush(Qt.NoBrush)
            p.drawPolygon(tri)
            p.setPen(QColor(200, 170, 255))
            p.drawText(QPointF(pt.x() + 8, pt.y() + 4), w.waypoint_id)

        # Seçili uçağın rota hattı
        if selected and selected.route:
            p.setPen(QPen(QColor(180, 140, 255, 170), 1.2, Qt.DashLine))
            prev = self.to_screen(selected.x, selected.y)
            for w in selected.route:
                nxt = self.to_screen(w.x, w.y)
                p.drawLine(prev, nxt)
                prev = nxt

    def _draw_conflict_links(self, p: QPainter) -> None:
        # Çatışan uçaklar arasındaki bağlantı çizgisi
        for alert in self.simulation.detector.active_alerts:
            a = self.simulation.aircraft.get(alert.aircraft_ids[0])
            b = self.simulation.aircraft.get(alert.aircraft_ids[1])
            if a and b:
                color = SEVERITY_COLORS[alert.severity]
                p.setPen(QPen(color, 1.5, Qt.DashLine))
                p.drawLine(self.to_screen(a.x, a.y), self.to_screen(b.x, b.y))

    def _draw_aircraft(self, p: QPainter, ac: Aircraft, severity: Optional[AlertSeverity]) -> None:
        is_emg = ac.emergency is not None or ac.squawk_code == "7700"
        if is_emg:
            color = EMERGENCY_COLOR
        else:
            color = SEVERITY_COLORS.get(severity, NORMAL_AC)

        pt = self.to_screen(ac.x, ac.y)

        # 1. Geçmiş radar izleri (Phosphor trail)
        if self.show_trails:
            p.setPen(Qt.NoPen)
            for i, (tx, ty) in enumerate(ac.trail):
                shade = QColor(color)
                shade.setAlpha(30 + int(130 * i / max(1, len(ac.trail))))
                p.setBrush(shade)
                tp = self.to_screen(tx, ty)
                p.drawEllipse(tp, 1.6, 1.6)

        # 2. Hız Vektörü (Gelecekteki konum çizgisi)
        if self.show_speed_vectors and ac.flight_state is not FlightState.LANDED:
            rad = math.radians(ac.heading_deg)
            length = (ac.speed_kt / 3600.0) * (self.vector_minutes * 60.0) * self._scale
            p.setPen(QPen(color.lighter(120), 1.2, Qt.SolidLine))
            v_end = QPointF(pt.x() + math.sin(rad) * length, pt.y() - math.cos(rad) * length)
            p.drawLine(pt, v_end)
            # Vektör ucu küçük çentik
            p.drawEllipse(v_end, 1.5, 1.5)

        # 3. Uçak Sembolü (Chevron)
        p.save()
        p.translate(pt)
        p.rotate(ac.heading_deg)
        p.setBrush(color)
        p.setPen(QPen(color.darker(160), 1))
        # Havacılık radar hedefi üçgeni
        p.drawPolygon(QPolygonF([
            QPointF(0, -9),
            QPointF(6, 6),
            QPointF(0, 3),
            QPointF(-6, 6),
        ]))
        p.restore()

        # 4. Seçili Uçak Halkası & Ayrım Çemberi
        if ac.aircraft_id == self.selected_id or ac.aircraft_id == self.hovered_id:
            p.setBrush(Qt.NoBrush)
            halo_color = QColor(255, 255, 255) if ac.aircraft_id == self.selected_id else QColor(100, 220, 255)
            p.setPen(QPen(halo_color, 1.5))
            p.drawEllipse(pt, 14, 14)

            # Yatay ayrım güvenlik dairesi (örn. 5 NM)
            r = self.simulation.detector.config.minima.horizontal_nm * self._scale
            p.setPen(QPen(QColor(255, 255, 255, 75), 1, Qt.DashLine))
            p.drawEllipse(pt, r, r)

        # 5. Profesyonel Full Data Block (Uçak Bilgi Etiketi)
        if self.show_data_blocks:
            self._draw_data_block(p, ac, pt, color, is_emg)

    def _draw_data_block(self, p: QPainter, ac: Aircraft, pt: QPointF, color: QColor, is_emg: bool) -> None:
        p.setFont(QFont("Consolas", 8, QFont.Bold))

        # Lider Çizgisi (Leader Line)
        lx, ly = pt.x() + 18, pt.y() - 20
        p.setPen(QPen(QColor(color.red(), color.green(), color.blue(), 140), 1))
        p.drawLine(pt, QPointF(lx, ly + 14))

        # Satır 1: Callsign ve Acil Durum / Squawk
        callsign_text = ac.aircraft_id
        if is_emg:
            callsign_text += f" [{ac.emergency or 'EMG 7700'}]"

        # Satır 2: FL ve Hız
        arrow = {FlightState.CLIMB: "↑", FlightState.DESCEND: "↓"}.get(ac.flight_state, "=")
        fl_text = f"FL{ac.altitude_ft / 100:03.0f}{arrow} {ac.speed_kt:.0f}kt"

        # Satır 3: Tip ve Hedef / Yakıt
        type_text = f"{ac.aircraft_type} SQ:{ac.squawk_code}"
        if ac.destination_airport:
            type_text += f" → {ac.destination_airport}"

        # Arka plan kutusu
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(10, 28, 38, 200))
        p.drawRoundedRect(lx - 2, ly - 12, 115, 38, 3, 3)

        # Metinler
        p.setPen(color)
        p.drawText(QPointF(lx + 2, ly), callsign_text)
        p.setPen(color.lighter(130))
        p.drawText(QPointF(lx + 2, ly + 12), fl_text)
        p.setFont(QFont("Consolas", 7))
        p.setPen(QColor(160, 200, 215))
        p.drawText(QPointF(lx + 2, ly + 23), type_text)

    def _draw_hud_info(self, p: QPainter) -> None:
        """Sol üst köşede radar durumu ve koordinat ölçeği."""
        p.setFont(QFont("Consolas", 8))
        p.setPen(QColor(90, 180, 200))
        hud_lines = [
            f"RANGE: {self.range_nm:.0f} NM",
            f"TRAFFIC: {len(self.simulation.aircraft)} AC",
            f"ALERTS: {len(self.simulation.detector.active_alerts)}",
            f"SCORE: {self.simulation.safety_score:.0f}%",
        ]
        if self.simulation.wind_vx_kt != 0 or self.simulation.wind_vy_kt != 0:
            w_speed = math.hypot(self.simulation.wind_vx_kt, self.simulation.wind_vy_kt)
            hud_lines.append(f"WIND: {w_speed:.0f} kt")

        y = 20
        for line in hud_lines:
            p.drawText(12, y, line)
            y += 14
