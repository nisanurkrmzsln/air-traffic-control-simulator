"""Hava durumu ve fırtına hücresi testleri."""
from main import find_scenario
from src.models.weather import WeatherCell, WeatherSeverity


def test_weather_cell_drift():
    # 3600 kt doğu yönünde sürüklenen fırtına: 1 saniyede 1 NM doğuya gitmeli
    cell = WeatherCell("CB01", center_x=0.0, center_y=0.0, radius_nm=10.0,
                       drift_vx_kt=3600.0, drift_vy_kt=0.0)
    cell.step(1.0)
    assert abs(cell.center_x - 1.0) < 1e-4
    assert abs(cell.center_y - 0.0) < 1e-4


def test_weather_cell_contains():
    cell = WeatherCell("CB02", center_x=10.0, center_y=10.0, radius_nm=5.0,
                       top_altitude_ft=35000.0, severity=WeatherSeverity.EXTREME)

    # Hücre merkezinde ve FL300'de: içinde
    assert cell.contains(10.0, 10.0, 30000.0) is True

    # Hücre sınırının içinde (3 NM uzakta): içinde
    assert cell.contains(12.0, 10.0, 25000.0) is True

    # Hücre yarıçapı dışında (8 NM uzakta): dışında
    assert cell.contains(18.0, 10.0, 25000.0) is False

    # Hücrenin yatayda tam içinde ama fırtına tavanının üstünde (FL410): dışında
    assert cell.contains(10.0, 10.0, 41000.0) is False


def test_s13_reset_repeats_weather_motion():
    sim = find_scenario("S13").build_simulation()

    def positions():
        return [(cell.center_x, cell.center_y) for cell in sim.weather_cells]

    initial = positions()
    sim.run_for(20)
    advanced = positions()
    assert advanced != initial
    for _ in range(2):
        sim.reset()
        assert positions() == initial
        sim.run_for(20)
        assert positions() == advanced
