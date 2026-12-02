"""Gelişmiş Ana Pencere: Radar, Uçuş Yönetimi, Otomatik Çözüm Önerileri,
Havaalanı/Pist Yaklaşma, Katman Kontrolleri ve ATC Skor Değerlendirmesi.
"""
from __future__ import annotations

import math
from pathlib import Path
from typing import Optional

from PySide6.QtCore import QElapsedTimer, Qt, QTimer
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDoubleSpinBox, QFileDialog, QFormLayout, QGroupBox,
    QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMainWindow,
    QMessageBox, QPlainTextEdit, QProgressBar, QPushButton, QSlider, QScrollArea, QSplitter,
    QTabWidget, QVBoxLayout, QWidget,
)

from src.core.scenario import Scenario, list_scenarios, load_scenario, save_scenario
from src.core.simulation import SimState, Simulation
from src.models.aircraft import Aircraft, FlightState
from src.models.command import CommandStatus, CommandType
from src.models.event import Event, EventType
from src.safety.advisory import ConflictAdvisory
from src.ui.radar_view import RadarView

SPEEDS = [1, 2, 5, 10, 20]


def _mmss(seconds: float) -> str:
    return f"{int(seconds) // 60:02d}:{int(seconds) % 60:02d}"


CONSOLE_STYLE = """
QMainWindow, QWidget {
    background-color: #0c1821;
    color: #e0f0f5;
    font-family: 'Segoe UI', 'Consolas', sans-serif;
    font-size: 12px;
}
QGroupBox {
    border: 1px solid #1e3a47;
    border-radius: 4px;
    margin-top: 10px;
    font-weight: bold;
    color: #72c8e8;
    padding-top: 12px;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 8px;
    padding: 0 4px;
}
QPushButton {
    background-color: #173646;
    border: 1px solid #2a5a73;
    border-radius: 3px;
    color: #c7ebfa;
    padding: 5px 10px;
    font-weight: bold;
}
QPushButton:hover {
    background-color: #24526a;
    border-color: #4da3cf;
}
QPushButton:pressed {
    background-color: #0f2430;
}
QPushButton#actionBtn {
    background-color: #195e42;
    border-color: #2eb882;
    color: #e6fff5;
}
QPushButton#actionBtn:hover {
    background-color: #227d58;
}
QPushButton#emgBtn {
    background-color: #7a1d1d;
    border-color: #bd3131;
    color: #ffeded;
}
QPushButton#emgBtn:hover {
    background-color: #a12727;
}
QComboBox, QDoubleSpinBox, QLineEdit {
    background-color: #0a141b;
    border: 1px solid #204152;
    border-radius: 3px;
    color: #e0f0f5;
    padding: 3px 6px;
}
QTabWidget::pane {
    border: 1px solid #1e3a47;
    background-color: #0d1b24;
}
QTabBar::tab {
    background-color: #09131a;
    border: 1px solid #19313d;
    color: #8bb8cb;
    padding: 6px 7px;
    margin-right: 2px;
    border-top-left-radius: 4px;
    border-top-right-radius: 4px;
}
QTabBar::tab:selected {
    background-color: #0d1b24;
    border-bottom-color: #0d1b24;
    color: #47c1eb;
    font-weight: bold;
}
QPlainTextEdit, QListWidget {
    background-color: #071017;
    border: 1px solid #17323f;
    color: #c0d8e2;
    font-family: 'Consolas', monospace;
    font-size: 11px;
}
QProgressBar {
    border: 1px solid #204557;
    border-radius: 3px;
    text-align: center;
    background-color: #081218;
    color: #ffffff;
    font-weight: bold;
}
QProgressBar::chunk {
    background-color: #2eb882;
}
"""


class MainWindow(QMainWindow):
    def __init__(self, scenario: Scenario, repository=None) -> None:
        super().__init__()
        self.setWindowTitle("Hava Trafik Kontrol ve Çarpışma Önleme Simülatörü — Professional ATC Suite")
        self.resize(1340, 840)
        self.setStyleSheet(CONSOLE_STYLE)

        self.repository = repository
        self.scenario = scenario
        self.sim: Simulation = scenario.build_simulation()
        self._attach(self.sim)

        # Radar Ekranı
        self.radar = RadarView(self.sim)
        self.radar.aircraft_selected.connect(self._on_selected)

        # Yan Panel (Sekmeli Kontrolör Konsolu)
        side_layout = QVBoxLayout()
        side_layout.addWidget(self._build_top_simulation_box())

        self.tabs = QTabWidget()
        for page, title in (
            (self._build_flight_control_tab(), "Uçuş & Komut"),
            (self._build_advisory_tab(), "Çözüm Önerisi"),
            (self._build_layers_tab(), "Katmanlar"),
            (self._build_spawn_tab(), "Trafik Ekle"),
            (self._build_evaluation_tab(), "ATC Karnesi"),
        ):
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setWidget(page)
            self.tabs.addTab(scroll, title)
        side_layout.addWidget(self.tabs, 1)

        side_widget = QWidget()
        side_widget.setLayout(side_layout)
        side_widget.setMinimumWidth(350)

        # Üst Splitter: Sol Radar, Sağ Yan Konsol
        top_splitter = QSplitter(Qt.Horizontal)
        top_splitter.addWidget(self.radar)
        top_splitter.addWidget(side_widget)
        top_splitter.setChildrenCollapsible(False)
        top_splitter.setSizes([800, 520])

        # Alt Olay Günlüğü
        self.log = QPlainTextEdit(readOnly=True)
        self.log.setMaximumBlockCount(1000)
        self.log.setMaximumHeight(140)
        self._replay_events()

        central = QWidget()
        lay = QVBoxLayout(central)
        lay.addWidget(top_splitter, 1)

        # Olay paneli başlığı ve filtreleme butonu
        log_header = QHBoxLayout()
        log_header.addWidget(QLabel("📡 Canlı ATC Olay ve Güvenlik Kayıtları"))
        clear_log_btn = QPushButton("Temizle")
        clear_log_btn.clicked.connect(self.log.clear)
        log_header.addStretch(1)
        log_header.addWidget(clear_log_btn)
        lay.addLayout(log_header)
        lay.addWidget(self.log)
        self.setCentralWidget(central)

        # Zamanlayıcı
        self._clock = QElapsedTimer()
        self._clock.start()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(33)
        self._last_alert_text = ""
        self.statusBar().showMessage(f"Senaryo: {scenario.scenario_id} — {scenario.name}")

    # -- Üst Simülasyon Kontrol Kutusu -------------------------------------------
    def _build_top_simulation_box(self) -> QGroupBox:
        box = QGroupBox("Simülasyon Kontrolü")
        lay = QVBoxLayout(box)

        # Senaryo seçimi
        row1 = QHBoxLayout()
        self.scenario_combo = QComboBox()
        self._scenario_paths = list_scenarios()
        for path in self._scenario_paths:
            self.scenario_combo.addItem(path.stem, path)
        idx = next((i for i, p in enumerate(self._scenario_paths)
                    if p.stem.startswith(self.scenario.scenario_id)), 0)
        self.scenario_combo.setCurrentIndex(idx)
        load_btn = QPushButton("Yükle")
        load_btn.clicked.connect(self._load_selected_scenario)
        row1.addWidget(self.scenario_combo, 1)
        row1.addWidget(load_btn)
        lay.addLayout(row1)

        files = QHBoxLayout()
        open_btn = QPushButton("Dosyadan Aç")
        open_btn.clicked.connect(self._open_scenario_file)
        save_btn = QPushButton("Senaryoyu Kaydet")
        save_btn.clicked.connect(self._save_scenario_file)
        files.addWidget(open_btn)
        files.addWidget(save_btn)
        lay.addLayout(files)

        self.remove_btn = QPushButton("Seçili Uçağı Kaldır")
        self.remove_btn.setEnabled(False)
        self.remove_btn.clicked.connect(self._remove_selected_aircraft)
        lay.addWidget(self.remove_btn)

        # Başlat / Sıfırla / Hız
        row2 = QHBoxLayout()
        self.start_btn = QPushButton("Başlat")
        self.start_btn.setObjectName("actionBtn")
        self.start_btn.clicked.connect(self._toggle_run)
        reset_btn = QPushButton("Sıfırla")
        reset_btn.clicked.connect(lambda: self._send(CommandType.RESET_SIMULATION))
        self.speed_combo = QComboBox()
        for s in SPEEDS:
            self.speed_combo.addItem(f"{s}x", s)
        self.speed_combo.currentIndexChanged.connect(
            lambda: self.sim.set_time_multiplier(self.speed_combo.currentData()))
        row2.addWidget(self.start_btn)
        row2.addWidget(reset_btn)
        row2.addWidget(self.speed_combo)
        lay.addLayout(row2)

        self.time_label = QLabel()
        self.time_label.setFont(QFont("Consolas", 9, QFont.Bold))
        self.time_label.setWordWrap(True)
        lay.addWidget(self.time_label)
        return box

    # -- Tab 1: Uçuş & Komut Paneli --------------------------------------------
    def _build_flight_control_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)

        # Uçak Bilgi Paneli
        info_box = QGroupBox("Seçili Uçak Telemetrisi")
        form = QFormLayout(info_box)
        self.info = {
            k: QLabel("—") for k in (
                "Kimlik", "Tip & Squawk", "Konum (NM)", "İrtifa & Dikey Hız",
                "Hız & Yön", "Durum & Yakıt", "Hedefler", "Rota / Pist"
            )
        }
        for k, lbl in self.info.items():
            lbl.setWordWrap(True)
            form.addRow(k, lbl)
        lay.addWidget(info_box)

        # Standart Komutlar (Yön, İrtifa, Hız)
        cmd_box = QGroupBox("Vektörleme & İrtifa Komutları")
        cmd_form = QFormLayout(cmd_box)
        self.heading_spin = self._spin(0, 360, 5, 0, "°")
        self.altitude_spin = self._spin(0, 50000, 500, 0, " ft")
        self.speed_spin = self._spin(0, 800, 10, 0, " kt")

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
            cmd_form.addRow(label, row)
        lay.addWidget(cmd_box)

        # İleri Seviye Operasyonlar (ILS İniş, Direct, Squawk, Emergency)
        ops_box = QGroupBox("Havacılık Operasyonları")
        ops_form = QFormLayout(ops_box)

        # ILS İniş İzni
        self.runway_combo = QComboBox()
        self._refresh_runway_combo()
        ils_btn = QPushButton("İniş İzni Ver")
        ils_btn.setObjectName("actionBtn")
        ils_btn.clicked.connect(self._on_cleared_ils)
        r_row = QHBoxLayout()
        r_row.addWidget(self.runway_combo, 1)
        r_row.addWidget(ils_btn)
        ops_form.addRow("ILS Yaklaşma", r_row)

        # Direct-to Waypoint
        self.direct_wp_combo = QComboBox()
        self._refresh_wp_combo()
        direct_btn = QPushButton("Direct")
        direct_btn.clicked.connect(self._on_direct_to)
        w_row = QHBoxLayout()
        w_row.addWidget(self.direct_wp_combo, 1)
        w_row.addWidget(direct_btn)
        ops_form.addRow("Direct To", w_row)

        # Squawk Ayarla
        self.squawk_edit = QLineEdit("2000")
        sq_btn = QPushButton("Ayarla")
        sq_btn.clicked.connect(self._on_set_squawk)
        sq_row = QHBoxLayout()
        sq_row.addWidget(self.squawk_edit, 1)
        sq_row.addWidget(sq_btn)
        ops_form.addRow("Squawk Kodu", sq_row)

        # Acil Durum Deklare Et
        emg_btn = QPushButton("MAYDAY / Squawk 7700 İlan Et")
        emg_btn.setObjectName("emgBtn")
        emg_btn.clicked.connect(self._on_declare_emergency)
        ops_form.addRow("Acil Durum", emg_btn)

        lay.addWidget(ops_box)
        lay.addStretch(1)
        return w

    # -- Tab 2: Çözüm Önerisi (Conflict Resolution Advisory) ---------------------
    def _build_advisory_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)

        alert_box = QGroupBox("Aktif Çatışmalar & Uyarılar")
        ab_lay = QVBoxLayout(alert_box)
        self.alert_list = QListWidget()
        self.alert_list.setWordWrap(True)
        ab_lay.addWidget(self.alert_list)
        lay.addWidget(alert_box, 1)

        adv_box = QGroupBox("Otomatik Çözüm Önerisi (AI Advisory)")
        av_lay = QVBoxLayout(adv_box)

        self.adv_text = QLabel("Şu anda aktif bir çatışma çözümü gerekmiyor.")
        self.adv_text.setWordWrap(True)
        self.adv_text.setStyleSheet("color: #92d6ef; padding: 6px; font-weight: bold;")
        av_lay.addWidget(self.adv_text)

        self.apply_adv_btn = QPushButton("Tavsiye Edilen Manevrayı Uygula")
        self.apply_adv_btn.setObjectName("actionBtn")
        self.apply_adv_btn.setEnabled(False)
        self.apply_adv_btn.clicked.connect(self._apply_current_advisory)
        av_lay.addWidget(self.apply_adv_btn)

        lay.addWidget(adv_box)
        self._current_advisory: Optional[ConflictAdvisory] = None
        return w

    # -- Tab 3: Katman Kontrolleri ----------------------------------------------
    def _build_layers_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        box = QGroupBox("Radar Ekran Katmanları")
        b_lay = QVBoxLayout(box)

        layers = [
            ("Izgara ve Pusula Gülü", "show_grid"),
            ("Hava Sahası Waypoint'leri", "show_waypoints"),
            ("Havaalanları ve ILS Pist Konileri", "show_airports"),
            ("Fırtına Hücreleri (Hava Durumu)", "show_weather"),
            ("Yasak / Tahditli Hava Sahaları", "show_airspace"),
            ("Hız Vektör Projeksiyonu", "show_speed_vectors"),
            ("Radar Geçmiş İzleri (Trails)", "show_trails"),
            ("Uçak Bilgi Etiketleri (Data Block)", "show_data_blocks"),
        ]
        for title, attr in layers:
            cb = QCheckBox(title)
            cb.setChecked(getattr(self.radar, attr))
            cb.toggled.connect(lambda val, a=attr: self._toggle_layer(a, val))
            b_lay.addWidget(cb)

        # Vektör süresi slider
        b_lay.addWidget(QLabel("Hız Vektör Uzunluğu (Dakika):"))
        vec_slider = QSlider(Qt.Horizontal)
        vec_slider.setRange(1, 5)
        vec_slider.setValue(int(self.radar.vector_minutes))
        vec_lbl = QLabel(f"{self.radar.vector_minutes:.0f} dakika")
        vec_slider.valueChanged.connect(lambda val: (
            setattr(self.radar, "vector_minutes", float(val)),
            vec_lbl.setText(f"{val} dakika"),
            self.radar.update()
        ))
        b_lay.addWidget(vec_slider)
        b_lay.addWidget(vec_lbl)

        lay.addWidget(box)
        lay.addStretch(1)
        return w

    def _toggle_layer(self, attr: str, val: bool) -> None:
        setattr(self.radar, attr, val)
        self.radar.update()

    # -- Tab 4: Trafik Ekleme & Spawn ------------------------------------------
    def _build_spawn_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        box = QGroupBox("Hava Sahasına Yeni Uçak Fırlat")
        form = QFormLayout(box)

        self.spawn_id = QLineEdit("THY999")
        self.spawn_type = QComboBox()
        self.spawn_type.addItems(["B738", "A320", "B77W", "C172", "F16"])
        self.spawn_x = self._spin(-100, 100, 5, 1, " NM")
        self.spawn_x.setValue(25.0)
        self.spawn_y = self._spin(-100, 100, 5, 1, " NM")
        self.spawn_y.setValue(25.0)
        self.spawn_alt = self._spin(1000, 45000, 1000, 0, " ft")
        self.spawn_alt.setValue(28000)
        self.spawn_spd = self._spin(100, 600, 10, 0, " kt")
        self.spawn_spd.setValue(380)
        self.spawn_hdg = self._spin(0, 360, 5, 0, "°")
        self.spawn_hdg.setValue(220)

        form.addRow("Çağrı Adı (Callsign)", self.spawn_id)
        form.addRow("Uçak Tipi", self.spawn_type)
        form.addRow("Başlangıç X", self.spawn_x)
        form.addRow("Başlangıç Y", self.spawn_y)
        form.addRow("İrtifa", self.spawn_alt)
        form.addRow("Hız", self.spawn_spd)
        form.addRow("Yön", self.spawn_hdg)

        spawn_btn = QPushButton("Uçağı Sahaya Fırlat")
        spawn_btn.setObjectName("actionBtn")
        spawn_btn.clicked.connect(self._on_spawn_aircraft)
        form.addRow("", spawn_btn)

        lay.addWidget(box)
        lay.addStretch(1)
        return w

    def _on_spawn_aircraft(self) -> None:
        acid = self.spawn_id.text().strip().upper()
        if not acid:
            self.statusBar().showMessage("Geçersiz uçak kimliği!")
            return
        if acid in self.sim.aircraft:
            self.statusBar().showMessage(f"{acid} kimlikli uçak zaten var!")
            return

        ac = Aircraft(
            aircraft_id=acid,
            aircraft_type=self.spawn_type.currentText(),
            x=self.spawn_x.value(),
            y=self.spawn_y.value(),
            altitude_ft=self.spawn_alt.value(),
            speed_kt=self.spawn_spd.value(),
            heading_deg=self.spawn_hdg.value(),
            squawk_code=f"{abs(hash(acid)) % 7000 + 1000:04d}",
        )
        self.sim.submit_command(CommandType.SPAWN_AIRCRAFT, acid, ac)
        self.radar.set_selected(acid)
        self._on_selected(acid)
        self.statusBar().showMessage(f"{acid} başarıyla hava sahasına eklendi.")

    # -- Tab 5: ATC Karnesi ve Değerlendirme ------------------------------------
    def _build_evaluation_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        box = QGroupBox("Operasyonel Performans Karnesi")
        form = QFormLayout(box)

        self.score_bar = QProgressBar()
        self.score_bar.setRange(0, 100)
        self.score_bar.setValue(100)
        form.addRow("Güvenlik Skoru", self.score_bar)

        self.stat_traffic = QLabel("0")
        self.stat_landings = QLabel("0")
        self.stat_violations = QLabel("0")
        self.stat_events = QLabel("0")

        form.addRow("Yönetilen Uçak", self.stat_traffic)
        form.addRow("Başarılı İnişler", self.stat_landings)
        form.addRow("Ayrım İhlalleri", self.stat_violations)
        form.addRow("Toplam Olay", self.stat_events)

        report_btn = QPushButton("Uçuş Emniyet Raporu Dışa Aktar")
        report_btn.clicked.connect(self._export_safety_report)
        form.addRow("", report_btn)

        lay.addWidget(box)
        lay.addStretch(1)
        return w

    def _export_safety_report(self) -> None:
        filename, _ = QFileDialog.getSaveFileName(
            self, "ATC Emniyet Raporunu Kaydet", "ATC_Guvenlik_Raporu.txt", "Metin Dosyaları (*.txt)"
        )
        if not filename:
            return
        lines = [
            "=" * 60,
            "HAVA TRAFİK KONTROL VE EMNİYET DEĞERLENDİRME RAPORU",
            "=" * 60,
            f"Senaryo: {self.scenario.scenario_id} - {self.scenario.name}",
            f"Simülasyon Süresi: {_mmss(self.sim.time_s)}",
            f"Genel Güvenlik Skoru: %{self.sim.safety_score:.1f}",
            "-" * 60,
            f"Toplam Yönetilen Uçak: {self.sim.total_aircraft_handled}",
            f"Başarılı İniş Sayısı: {self.sim.successful_landings}",
            f"Ayrım İhlali Sayısı: {self.sim.separation_violations}",
            f"Toplam Olay Sayısı: {len(self.sim.events)}",
            "-" * 60,
            "OLAY GÜNLÜĞÜ ÖZETİ:",
        ]
        for e in self.sim.events[-30:]:
            lines.append(f"[{_mmss(e.sim_time_s)}] {e.event_type.value}: {e.description}")
        lines.append("=" * 60)
        Path(filename).write_text("\n".join(lines), encoding="utf-8")
        QMessageBox.information(self, "Rapor Kaydedildi", f"Emniyet raporu kaydedildi:\n{filename}")

    # -- Yardımcı Arayüz Fonksiyonları ------------------------------------------
    @staticmethod
    def _spin(lo: float, hi: float, step: float, decimals: int, suffix: str) -> QDoubleSpinBox:
        s = QDoubleSpinBox()
        s.setRange(lo, hi)
        s.setSingleStep(step)
        s.setDecimals(decimals)
        s.setSuffix(suffix)
        return s

    def _refresh_runway_combo(self) -> None:
        self.runway_combo.clear()
        for apt in self.sim.airports.values():
            for r in apt.runways:
                self.runway_combo.addItem(f"{apt.icao_code} - Pist {r.runway_id}", r.runway_id)

    def _refresh_wp_combo(self) -> None:
        self.direct_wp_combo.clear()
        for w in self.sim.map_waypoints:
            self.direct_wp_combo.addItem(w.waypoint_id, w)

    # -- Simülasyon Bağlantıları & Döngü ----------------------------------------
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
        self._load_path(self.scenario_combo.currentData())

    def _open_scenario_file(self) -> None:
        filename, _ = QFileDialog.getOpenFileName(self, "Senaryo aç", "", "Senaryo (*.json)")
        if filename:
            self._load_path(Path(filename))

    def _save_scenario_file(self) -> None:
        filename, _ = QFileDialog.getSaveFileName(
            self, "Senaryoyu kaydet", f"{self.scenario.scenario_id}_kayit.json", "Senaryo (*.json)")
        if not filename:
            return
        path = Path(filename)
        try:
            save_scenario(path, self.scenario, self.sim)
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, "Kayıt başarısız", str(exc))
            return
        self._select_scenario_path(path)
        self.statusBar().showMessage(f"Senaryo kaydedildi: {path}")

    def _select_scenario_path(self, path: Path) -> None:
        index = next((i for i in range(self.scenario_combo.count())
                      if self.scenario_combo.itemData(i) == path), -1)
        if index < 0:
            self.scenario_combo.addItem(path.stem, path)
            index = self.scenario_combo.count() - 1
        self.scenario_combo.setCurrentIndex(index)

    def _load_path(self, path: Path) -> None:
        try:
            scenario = load_scenario(path)
            sim = scenario.build_simulation()
        except (ValueError, TypeError, AttributeError, IndexError) as exc:
            self.statusBar().showMessage(f"Senaryo yüklenemedi: {exc}")
            return
        self._select_scenario_path(path)
        self.scenario, self.sim = scenario, sim
        sim.set_time_multiplier(self.speed_combo.currentData())
        self._attach(sim)
        self.radar.set_simulation(sim)
        self._refresh_runway_combo()
        self._refresh_wp_combo()
        self._replay_events()
        self._on_selected("")
        self.statusBar().showMessage(f"{scenario.scenario_id}: {scenario.name} — {scenario.description}")

    # -- Komut Yürütme ---------------------------------------------------------
    def _send(self, ctype: CommandType, aircraft_id: Optional[str] = None, value=None) -> None:
        cmd = self.sim.submit_command(ctype, aircraft_id, value)
        if cmd.status is CommandStatus.REJECTED:
            self.statusBar().showMessage(f"Komut reddedildi: {cmd.message}")
        else:
            self.statusBar().showMessage(f"Komut uygulandı: {cmd.message}")
        if ctype is CommandType.RESET_SIMULATION:
            self._on_selected("")

    def _send_aircraft(self, ctype: CommandType, value) -> None:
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

    # -- Havacılık Operasyon Tetikleyicileri -------------------------------------
    def _on_cleared_ils(self) -> None:
        rwy = self.runway_combo.currentData()
        if not rwy:
            self.statusBar().showMessage("Kullanılabilir pist bulunamadı.")
            return
        self._send_aircraft(CommandType.CLEARED_ILS_APPROACH, rwy)

    def _on_direct_to(self) -> None:
        wp = self.direct_wp_combo.currentData()
        if not wp or not self.radar.selected_id:
            self.statusBar().showMessage("Uçak veya waypoint seçili değil.")
            return
        ac = self.sim.aircraft.get(self.radar.selected_id)
        if ac:
            hdg = math.degrees(math.atan2(wp.x - ac.x, wp.y - ac.y)) % 360.0
            self._send_aircraft(CommandType.SET_HEADING, hdg)
            self.statusBar().showMessage(f"{ac.aircraft_id} doğrudan {wp.waypoint_id} noktasına yönlendirildi ({hdg:.0f}°).")

    def _on_set_squawk(self) -> None:
        sq = self.squawk_edit.text().strip()
        self._send_aircraft(CommandType.SET_SQUAWK, sq)

    def _on_declare_emergency(self) -> None:
        self._send_aircraft(CommandType.TRIGGER_EMERGENCY, "MAYDAY")

    def _apply_current_advisory(self) -> None:
        if not self._current_advisory:
            return
        adv = self._current_advisory
        self.sim.submit_command(CommandType.APPLY_ADVISORY, adv.target_aircraft_id, adv)
        self.statusBar().showMessage(f"Tavsiye uygulandı: {adv.explanation}")
        self.apply_adv_btn.setEnabled(False)

    # -- Bilgi ve Uyarı Güncellemeleri ------------------------------------------
    def _remove_selected_aircraft(self) -> None:
        aircraft_id = self.radar.selected_id
        if aircraft_id in self.sim.aircraft:
            self._send(CommandType.REMOVE_AIRCRAFT, aircraft_id)
            self._on_selected("")
            self._refresh_alerts_and_advisories()

    def _on_selected(self, aircraft_id: str) -> None:
        self.radar.set_selected(aircraft_id)
        ac = self.sim.aircraft.get(aircraft_id)
        if ac:
            self.heading_spin.setValue(ac.target_heading_deg)
            self.altitude_spin.setValue(ac.target_altitude_ft)
            self.speed_spin.setValue(ac.target_speed_kt)
            self.squawk_edit.setText(ac.squawk_code)
        self._refresh_info()

    def _refresh_info(self) -> None:
        ac = self.sim.aircraft.get(self.radar.selected_id)
        self.remove_btn.setEnabled(ac is not None)
        if ac is None:
            for w in self.info.values():
                w.setText("—")
            return
        i = self.info
        emg_tag = f" ⚠ {ac.emergency}" if ac.emergency else ""
        i["Kimlik"].setText(f"<b>{ac.aircraft_id}</b>{emg_tag}")
        i["Tip & Squawk"].setText(f"{ac.aircraft_type} (SQ: {ac.squawk_code})")
        i["Konum (NM)"].setText(f"x: {ac.x:+.1f}, y: {ac.y:+.1f}")
        i["İrtifa & Dikey Hız"].setText(f"FL{ac.altitude_ft/100:03.0f} ({ac.vertical_speed_fpm:+.0f} ft/dk)")
        i["Hız & Yön"].setText(f"{ac.speed_kt:.0f} kt / {ac.heading_deg:.0f}°")
        i["Durum & Yakıt"].setText(f"{ac.flight_state.value} | {ac.fuel_kg:,.0f} kg")
        i["Hedefler"].setText(f"{ac.target_heading_deg:.0f}° / FL{ac.target_altitude_ft/100:03.0f} / {ac.target_speed_kt:.0f}kt")

        route_str = " → ".join(w.waypoint_id for w in ac.route) if ac.route else ""
        if ac.assigned_runway_id:
            route_str = f"ILS Pist {ac.assigned_runway_id}" + (f" ({route_str})" if route_str else "")
        i["Rota / Pist"].setText(route_str or "Doğrudan Vektör")

    def _refresh_alerts_and_advisories(self) -> None:
        alerts = self.sim.detector.active_alerts
        text = "\n".join(f"[{a.severity.label}] {a.describe()}" for a in alerts)
        if text != self._last_alert_text:
            self._last_alert_text = text
            self.alert_list.clear()
            for a in alerts:
                item = QListWidgetItem(f"[{a.severity.label}] {a.describe()}")
                if a.severity.label == "KRİTİK":
                    item.setForeground(QColor(255, 75, 75))
                elif a.severity.label == "UYARI":
                    item.setForeground(QColor(255, 200, 50))
                else:
                    item.setForeground(QColor(90, 200, 255))
                self.alert_list.addItem(item)

        # Çözüm Önerisi (Advisory)
        advisories = self.sim.get_active_advisories()
        if advisories:
            self._current_advisory = advisories[0]
            adv = self._current_advisory
            self.adv_text.setText(
                f"🚨 ÇATIŞMA ÇÖZÜM TAVSİYESİ:\n\n"
                f"Hedef: {adv.target_aircraft_id} (Tehdit: {adv.other_aircraft_id})\n"
                f"{adv.explanation}\n\n"
                f"Beklenen Güvenli CPA: {adv.expected_cpa_nm:.1f} NM"
            )
            self.apply_adv_btn.setEnabled(True)
        else:
            self._current_advisory = None
            self.adv_text.setText("Şu anda aktif bir çatışma çözümü gerekmiyor. Tüm hava sahası ayrımı güvenli.")
            self.apply_adv_btn.setEnabled(False)

    def _refresh_evaluation(self) -> None:
        score = int(self.sim.safety_score)
        self.score_bar.setValue(score)
        if score >= 80:
            self.score_bar.setStyleSheet("QProgressBar::chunk { background-color: #2eb882; }")
        elif score >= 50:
            self.score_bar.setStyleSheet("QProgressBar::chunk { background-color: #f5a623; }")
        else:
            self.score_bar.setStyleSheet("QProgressBar::chunk { background-color: #d0021b; }")

        self.stat_traffic.setText(str(self.sim.total_aircraft_handled))
        self.stat_landings.setText(str(self.sim.successful_landings))
        self.stat_violations.setText(str(self.sim.separation_violations))
        self.stat_events.setText(str(len(self.sim.events)))

    # -- Ana Zaman Döngüsü -----------------------------------------------------
    def _tick(self) -> None:
        elapsed = self._clock.restart() / 1000.0
        self.sim.advance(min(elapsed, 0.25))

        state = {SimState.STOPPED: "Başlat", SimState.RUNNING: "Duraklat", SimState.PAUSED: "Devam"}
        self.start_btn.setText(state[self.sim.state])

        self.time_label.setText(
            f"⏱ Zaman: {_mmss(self.sim.time_s)} | {self.sim.state.value} | "
            f"Trafik: {len(self.sim.aircraft)} | Skor: %{self.sim.safety_score:.0f}"
        )

        self._refresh_info()
        self._refresh_alerts_and_advisories()
        self._refresh_evaluation()
        self.radar.update()
