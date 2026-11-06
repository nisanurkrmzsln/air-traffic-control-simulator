"""Yasak hava sahası testleri."""
from src.models.airspace import RestrictedArea


def test_restricted_area_contains():
    # 0,0 dan 10,10 a kare yasak bölge
    area = RestrictedArea(
        area_id="LTP-1", name="Güvenlik Sahası",
        polygon=[(0.0, 0.0), (10.0, 0.0), (10.0, 10.0), (0.0, 10.0)],
        lower_altitude_ft=0.0, upper_altitude_ft=20000.0, active=True
    )

    # Ortada ve 10,000 ft: içinde
    assert area.contains(5.0, 5.0, 10000.0) is True

    # Yatayda dışarıda (15, 5): dışında
    assert area.contains(15.0, 5.0, 10000.0) is False

    # Yatayda içeride ama tavanın üstünde (FL250): dışında
    assert area.contains(5.0, 5.0, 25000.0) is False

    # Pasif hale getirilirse: hiçbir uçak ihlal sayılmaz
    area.active = False
    assert area.contains(5.0, 5.0, 10000.0) is False
