"""Hava Trafik Kontrol ve Çarpışma Önleme Simülatörü — giriş noktası.

Kullanım:
    python main.py                          # arayüzü varsayılan senaryoyla aç
    python main.py --scenario S05           # senaryo kimliği/dosya adı öneki
    python main.py --list                   # senaryoları listele
    python main.py --headless --scenario S03 --duration 400   # arayüzsüz çalıştır
    python main.py --db data/events.db      # olayları SQLite'a kaydet
"""
from __future__ import annotations

import argparse
import sys

from src.core.scenario import DEFAULT_SCENARIO_DIR, ScenarioError, list_scenarios, load_scenario
from src.storage.event_repository import EventRepository

DEFAULT_SCENARIO = "S03"


def find_scenario(key: str):
    for path in list_scenarios(DEFAULT_SCENARIO_DIR):
        if path.stem.lower().startswith(key.lower()) or path.name.lower() == key.lower():
            return load_scenario(path)
    raise ScenarioError(f"Senaryo bulunamadı: {key}")


def run_headless(scenario, duration, repo) -> int:
    sim = scenario.build_simulation()
    if repo:
        repo.run_label = scenario.scenario_id
        repo.attach(sim)
    sim.start()
    sim.run_for(duration if duration else scenario.duration_s)
    print(f"{scenario.scenario_id} — {scenario.name}  (süre {sim.time_s:.0f} sn, seed={sim.seed})")
    for e in sim.events:
        print(f"  [{int(e.sim_time_s) // 60:02d}:{int(e.sim_time_s) % 60:02d}] {e.event_type.value}: {e.description}")
    print(f"Toplam uyarı: {len(sim.detector.resolved) + len(sim.detector.active_alerts)}")
    return 0


def run_gui(scenario, repo) -> int:
    try:
        from PySide6.QtWidgets import QApplication
        from src.ui.main_window import MainWindow
    except ImportError:
        print("PySide6 bulunamadı. Kurmak için: pip install -r requirements.txt\n"
              "(Arayüzsüz çalıştırmak için --headless kullanabilirsiniz.)", file=sys.stderr)
        return 1
    app = QApplication(sys.argv[:1])
    window = MainWindow(scenario, repo)
    window.show()
    return app.exec()


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Hava Trafik Kontrol Simülatörü")
    parser.add_argument("--scenario", default=DEFAULT_SCENARIO, help="Senaryo kimliği veya dosya adı öneki (örn. S03)")
    parser.add_argument("--list", action="store_true", help="Senaryoları listele")
    parser.add_argument("--headless", action="store_true", help="Arayüzsüz çalıştır, olayları yazdır")
    parser.add_argument("--duration", type=float, default=None, help="Headless süre (sn)")
    parser.add_argument("--db", default=None, help="Olayların kaydedileceği SQLite dosyası")
    args = parser.parse_args(argv)

    if args.list:
        for path in list_scenarios(DEFAULT_SCENARIO_DIR):
            sc = load_scenario(path)
            print(f"{path.stem:34s} {sc.name}")
        return 0
    try:
        scenario = find_scenario(args.scenario)
    except ScenarioError as exc:
        print(exc, file=sys.stderr)
        return 2
    repo = EventRepository(args.db) if args.db else None
    try:
        return run_headless(scenario, args.duration, repo) if args.headless else run_gui(scenario, repo)
    finally:
        if repo:
            repo.close()


if __name__ == "__main__":
    sys.exit(main())
