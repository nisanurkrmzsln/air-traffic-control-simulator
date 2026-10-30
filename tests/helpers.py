from src.models.aircraft import Aircraft


def make_aircraft(aircraft_id="AC1", x=0.0, y=0.0, alt=30000.0, spd=360.0, hdg=90.0, **kw) -> Aircraft:
    return Aircraft(aircraft_id=aircraft_id, x=x, y=y, altitude_ft=alt,
                    speed_kt=spd, heading_deg=hdg, **kw)
