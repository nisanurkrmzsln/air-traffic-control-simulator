"""Havaalanı, pist ve ILS yaklaşma testleri."""
from src.models.airport import Airport, Runway


def test_runway_properties():
    # 0,0 noktasından 0,3 noktasına kuzeye doğru pist (Pist 36/18)
    rwy = Runway("36", start_x=0.0, start_y=0.0, end_x=0.0, end_y=3.0, elevation_ft=100.0)
    assert rwy.length_nm == 3.0
    assert abs(rwy.heading_deg - 0.0) < 1e-4


def test_runway_ils_capture():
    # Pist 36: Touchdown (0,0), pist sonu (0,3). Yaklaşma güneyden (y < 0) kuzeye doğrudur.
    rwy = Runway("36", start_x=0.0, start_y=0.0, end_x=0.0, end_y=3.0, elevation_ft=0.0)

    # Uçak pist eşiğinin 6 NM güneyinde, tam eksende (x=0, y=-6) ve 3° süzülüş irtifasında (~1900 ft)
    captured, lat_err, vert_err = rwy.is_in_ils_capture(0.0, -6.0, 1910.0)
    assert captured is True
    assert abs(lat_err) < 0.1
    assert abs(vert_err) < 100.0

    # Uçak çok uzakta (25 NM) -> yakalanamaz
    captured_far, _, _ = rwy.is_in_ils_capture(0.0, -25.0, 5000.0)
    assert captured_far is False

    # Uçak eksenden çok sapmış (x=10, y=-6) -> yakalanamaz
    captured_off, _, _ = rwy.is_in_ils_capture(10.0, -6.0, 1910.0)
    assert captured_off is False


def test_airport_find_runway():
    apt = Airport(
        "LTFM", "İstanbul Havalimanı", x=0.0, y=0.0,
        runways=[
            Runway("35L", 0.0, 0.0, 0.0, 2.0),
            Runway("17R", 0.0, 2.0, 0.0, 0.0),
        ]
    )
    assert apt.find_runway("35L") is not None
    assert apt.find_runway("35l") is not None
    assert apt.find_runway("03") is None
