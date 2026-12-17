"""Where the sun is, without any library (PRD 5.2).

Meeus, Astronomical Algorithms, chapters 12, 22 and 25: the apparent solar
position to about 0.01 degrees, compared with NREL's SPA in the tests. Altitudes
are the true, topocentric ones: PRD 5.2 asks for the astronomical horizon, and
the terrain horizons are geometric too, so no bending of light is added.
"""

import math
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

J2000 = datetime(2000, 1, 1, 12, tzinfo=UTC)
DELTA_T_S = 69.0  # Terrestrial time minus universal time in the 2020s, seconds.
_PARALLAX_DEG = 8.794 / 3600  # Sun's horizontal parallax at 1 au.


@dataclass(frozen=True)
class Sun:
    """The sun at one instant, ready to be asked about any place."""

    declination: float  # radians
    right_ascension: float  # radians
    sidereal: float  # Greenwich apparent sidereal time, radians
    parallax: float  # degrees

    def at(self, lon: float, lat: float) -> tuple[float, float]:
        """(altitude, azimuth clockwise from true north) in degrees."""
        hour = self.sidereal + math.radians(lon) - self.right_ascension
        phi = math.radians(lat)
        sine = math.sin(phi) * math.sin(self.declination) + math.cos(phi) * math.cos(self.declination) * math.cos(hour)
        altitude = math.degrees(math.asin(max(-1.0, min(1.0, sine))))
        south = math.atan2(math.sin(hour), math.cos(hour) * math.sin(phi) - math.tan(self.declination) * math.cos(phi))
        azimuth = (math.degrees(south) + 180) % 360
        return altitude - self.parallax * math.cos(math.radians(altitude)), azimuth


def sun_at(instant: datetime) -> Sun:
    if instant.utcoffset() != timedelta(0):
        raise ValueError("the sun is looked up by UTC instant")
    days = (instant - J2000) / timedelta(days=1)
    t = (days + DELTA_T_S / 86400) / 36525  # Julian centuries of terrestrial time.
    rad = math.radians

    mean_longitude = 280.46646 + t * (36000.76983 + t * 0.0003032)
    anomaly = rad(357.52911 + t * (35999.05029 - t * 0.0001537))
    eccentricity = 0.016708634 - t * (0.000042037 + t * 0.0000001267)
    centre = (
        (1.914602 - t * (0.004817 + t * 0.000014)) * math.sin(anomaly)
        + (0.019993 - t * 0.000101) * math.sin(2 * anomaly)
        + 0.000289 * math.sin(3 * anomaly)
    )
    node = rad(125.04452 - 1934.136261 * t)
    moon = rad(218.3165 + 481267.8813 * t)
    nutation = (-17.20 * math.sin(node) - 1.32 * math.sin(2 * rad(mean_longitude)) - 0.23 * math.sin(2 * moon)) / 3600
    longitude = rad(mean_longitude + centre - 0.00569 + nutation)  # Apparent: aberration and nutation.
    distance = 1.000001018 * (1 - eccentricity**2) / (1 + eccentricity * math.cos(anomaly + rad(centre)))

    mean_tilt = 23.439291111 - t * (46.815 + t * (0.00059 - t * 0.001813)) / 3600
    tilt = rad(mean_tilt + (9.20 * math.cos(node) + 0.57 * math.cos(2 * rad(mean_longitude))) / 3600)

    sidereal = 280.46061837 + 360.98564736629 * days + t * t * (0.000387933 - t / 38710000)
    sidereal += nutation * math.cos(tilt)
    return Sun(
        declination=math.asin(math.sin(tilt) * math.sin(longitude)),
        right_ascension=math.atan2(math.cos(tilt) * math.sin(longitude), math.cos(longitude)),
        sidereal=rad(sidereal % 360),
        parallax=_PARALLAX_DEG / distance,
    )
