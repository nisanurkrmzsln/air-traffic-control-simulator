"""Ana pencere: radar, uçak bilgisi, komut paneli, simülasyon kontrolü, uyarı/olay paneli."""
from __future__ import annotations

from pathlib import Path
from typing import Optional

from PySide6.QtCore import QElapsedTimer, Qt, QTimer
from PySide6.QtWidgets import (
    QComboBox, QDoubleSpinBox, QFormLayout, QGroupBox, QHBoxLayout, QLabel,
    QListWidget, QMainWindow, QPlainTextEdit, QPushButton, QSplitter,
    QVBoxLayout, QWidget,
)

from src.core.scenario import Scenario, ScenarioError, list_scenarios, load_scenario
from src.core.simulation import SimState, Simulation
from src.models.command import CommandStatus, CommandType
from src.models.event import Event
from src.ui.radar_view import RadarView

SPEEDS = [1, 2, 5, 10, 20]


def _mmss(seconds: float) -> str:
    return f"{int(seconds) // 60:02d}:{int(seconds) % 60:02d}"


class MainWindow(QMainWindow):
    def __init__(self, scenario: Scenario, repository=None) -> None:
        super().__init__()
        self.setWindowTitle("Hava Trafik Kontrol ve Çarpışma Önleme Simülatörü")
        self.resize(1250, 780)
        self.repository = repository
        self.scenario = scenario
        self.sim: Simulation = scenario.build_simulation()
        self._attach(self.sim)

        self.radar = RadarView(self.sim)
        self.radar.aircraft_selected.connect(self._on_selected)

        side = QVBoxLayout()
        side.addWidget(self._build_control_box())
        side.addWidget(self._build_info_box())
        side.addWidget(self._build_command_box())
        side.addWidget(self._build_alert_box(), 1)
        side_w = QWidget()
        side_w.setLayout(side)
        side_w.setMaximumWidth(380)

        top = QSplitter(Qt.Horizontal)
        top.addWidget(self.radar)
        top.addWidget(side_w)
        top.setStretchFactor(0, 1)

        self.log = QPlainTextEdit(readOnly=True)
        self.log.setMaximumBlockCount(1000)
        self.log.setMaximumHeight(150)
        self._replay_events()

        central = QWidget()
        lay = QVBoxLayout(central)
        lay.addWidget(top, 1)
        lay.addWidget(QLabel("Olay kayıtları"))
        lay.addWidget(self.log)
        self.setCentralWidget(central)

        self._clock = QElapsedTimer()
        self._clock.start()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(33)
        self._last_alert_text = ""
        self.statusBar().showMessage(f"{scenario.scenario_id}: {scenario.name}")

    # -- Panel kurulumları -------------------------------------------------------------
    def _build_control_box(self) -> QGroupBox:
        box = QGroupBox("Simülasyon")
        lay = QVBoxLayout(box)
        row = QHBoxLayout()
        self.scenario_combo = QComboBox()
        self._scenario_paths = list_scenarios()
        for path in self._scenario_paths:
            self.scenario_combo.addItem(path.stem, path)
        idx = next((i for i, p in enumerate(self._scenario_paths)
                    if p.stem.startswith(self.scenario.scenario_id)), 0)
        self.scenario_combo.setCurrentIndex(idx)
        load_btn = QPushButton("Yükle")
        load_btn.clicked.connect(self._load_selected_scenario)
        row.addWidget(self.scenario_combo, 1)
        row.addWidget(load_btn)
        lay.addLayout(row)

        row = QHBoxLayout()
        self.start_btn = QPushButton("Başlat")
        self.start_btn.clicked.connect(self._toggle_run)
        reset_btn = QPushButton("Sıfırla")
        reset_btn.clicked.connect(lambda: self._send(CommandType.RESET_SIMULATION))
        self.speed_combo = QComboBox()
        for s in SPEEDS:
            self.speed_combo.addItem(f"{s}x", s)
        self.speed_combo.currentIndexChanged.connect(
            lambda: self.sim.set_time_multiplier(self.speed_combo.currentData()))
        row.addWidget(self.start_btn)
        row.addWidget(reset_btn)
        row.addWidget(self.speed_combo)
        lay.addLayout(row)

        self.time_label = QLabel()
        lay.addWidget(self.time_label)
        return box

    def _build_info_box(self) -> QGroupBox:
        box = QGroupBox("Seçili uçak")
        form = QFormLayout(box)
        self.info = {k: QLabel("—") for k in
                     ("Kimlik", "Konum (NM)", "İrtifa", "Hız", "Yön", "Dikey hız", "Durum", "Hedefler", "Rota")}
        for k, w in self.info.items():
            form.addRow(k, w)
        return box

    def _build_command_box(self) -> QGroupBox:
        box = QGroupBox("Komutlar")
        form = QFormLayout(box)
        self.heading_spin = self._spin(0, 360, 5, 0, "°")
        self.altitude_spin = self._spin(0, 45000, 500, 0, " ft")
        self.speed_spin = self._spin(0, 600, 10, 0, " kt")
        for label, spin, ctype in (
            ("Yön", self.heading_spin, CommandType.SET_HEADING),
            ("İrtifa", self.altitude_spin, CommandType.SET_ALTITUDE),
            ("Hız", self.speed_spin, CommandType.SET_SPEED),
        ):
            btn = QPushButton("Gönder")
            btn.clicked.connect(lambda _=False, c=ctype, s=spin: self._send_aircraft(c, s.value()))
            row = QHBoxLayout()
            row.addWidget(spin, 1)
            row.addWidget(btn)
            form.addRow(label, row)
        return box

    @staticmethod
    def _spin(lo: float, hi: float, step: float, decimals: int, suffix: str) -> QDoubleSpinBox:
        s = QDoubleSpinBox()
        s.setRange(lo, hi)
        s.setSingleStep(step)
        s.setDecimals(decimals)
        s.setSuffix(suffix)
        return s

    def _build_alert_box(self) -> QGroupBox:
        box = QGroupBox("Aktif uyarılar")
        lay = QVBoxLayout(box)
        self.alert_list = QListWidget()
        self.alert_list.setWordWrap(True)
        lay.addWidget(self.alert_list)
        return box

    # -- Simülasyon bağlama -------------------------------------------------------------
    def _attach(self, sim: Simulation) -> None:
        sim.subscribe(self._on_event)
        if self.repository is not None:
            self.repository.run_label = self.scenario.scenario_id
            self.repository.attach(sim)

    def _replay_events(self) -> None:
        self.log.clear()
        for event in self.sim.events:
            self._append_log(event)

    def _on_event(self, event: Event) -> None:
        if hasattr(self, "log"):
            self._append_log(event)

    def _append_log(self, event: Event) -> None:
        self.log.appendPlainText(f"[{_mmss(event.sim_time_s)}] {event.event_type.value}: {event.description}")

    def _load_selected_scenario(self) -> None:
        path: Optional[Path] = self.scenario_combo.currentData()
        try:
            scenario = load_scenario(path)
            sim = scenario.build_simulation()
        except ScenarioError as exc:
            self.statusBar().showMessage(f"Senaryo yüklenemedi: {exc}")
            return
        self.scenario, self.sim = scenario, sim
        sim.set_time_multiplier(self.speed_combo.currentData())
        self._attach(sim)
        self.radar.set_simulation(sim)
        self._replay_events()
        self._on_selected("")
        self.statusBar().showMessage(f"{scenario.scenario_id}: {scenario.name} — {scenario.description}")

    # -- Komutlar -------------------------------------------------------------------------
    def _send(self, ctype: CommandType, aircraft_id: Optional[str] = None, value=None) -> None:
        cmd = self.sim.submit_command(ctype, aircraft_id, value)
        if cmd.status is CommandStatus.REJECTED:
            self.statusBar().showMessage(f"Komut reddedildi: {cmd.message}")
        else:
            self.statusBar().showMessage(f"Komut uygulandı: {cmd.message}")
        if ctype is CommandType.RESET_SIMULATION:
            self._on_selected("")

    def _send_aircraft(self, ctype: CommandType, value: float) -> None:
        if not self.radar.selected_id:
            self.statusBar().showMessage("Önce radardan bir uçak seçin.")
            return
        self._send(ctype, self.radar.selected_id, value)

    def _toggle_run(self) -> None:
        if self.sim.state is SimState.RUNNING:
            self._send(CommandType.PAUSE_SIMULATION)
        elif self.sim.state is SimState.PAUSED:
            self._send(CommandType.RESUME_SIMULATION)
        else:
            self.sim.start()

    # -- Seçim ve bilgi paneli ---------------------------------------------------------------
    def _on_selected(self, aircraft_id: str) -> None:
        self.radar.set_selected(aircraft_id)
        ac = self.sim.aircraft.get(aircraft_id)
        if ac:  # Hedef değerleri komut kutularına yaz (kullanıcı düzenleyebilsin)
            self.heading_spin.setValue(ac.target_heading_deg)
            self.altitude_spin.setValue(ac.target_altitude_ft)
            self.speed_spin.setValue(ac.target_speed_kt)
        self._refresh_info()

    def _refresh_info(self) -> None:
        ac = self.sim.aircraft.get(self.radar.selected_id)
        if ac is None:
            for w in self.info.values():
                w.setText("—")
            return
        i = self.info
        i["Kimlik"].setText(f"{ac.aircraft_id} ({ac.aircraft_type})")
        i["Konum (NM)"].setText(f"x {ac.x:.1f}, y {ac.y:.1f}")
        i["İrtifa"].setText(f"{ac.altitude_ft:,.0f} ft")
        i["Hız"].setText(f"{ac.speed_kt:.0f} kt")
        i["Yön"].setText(f"{ac.heading_deg:.0f}°")
        i["Dikey hız"].setText(f"{ac.vertical_speed_fpm:+.0f} ft/dk")
        i["Durum"].setText(ac.flight_state.value)
        i["Hedefler"].setText(f"{ac.target_heading_deg:.0f}° / {ac.target_altitude_ft:,.0f} ft / {ac.target_speed_kt:.0f} kt")
        i["Rota"].setText(" → ".join(w.waypoint_id for w in ac.route) or "—")

    def _refresh_alerts(self) -> None:
        alerts = self.sim.detector.active_alerts
        text = "\n".join(f"[{a.severity.label}] {a.describe()}" for a in alerts)
        if text != self._last_alert_text:
            self._last_alert_text = text
            self.alert_list.clear()
            self.alert_list.addItems([f"[{a.severity.label}] {a.describe()}" for a in alerts])

    # -- Döngü ---------------------------------------------------------------------------------
    def _tick(self) -> None:
        elapsed = self._clock.restart() / 1000.0
        self.sim.advance(min(elapsed, 0.25))
        state = {SimState.STOPPED: "Başlat", SimState.RUNNING: "Duraklat", SimState.PAUSED: "Devam"}
        self.start_btn.setText(state[self.sim.state])
        self.time_label.setText(f"Süre {_mmss(self.sim.time_s)} — {self.sim.state.value} — "
                                f"{len(self.sim.aircraft)} uçak, {len(self.sim.detector.active_alerts)} uyarı")
        self._refresh_info()
        self._refresh_alerts()
        self.radar.update()
