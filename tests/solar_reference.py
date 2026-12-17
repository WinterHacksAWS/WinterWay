"""A small reference for the proposed `light` rule. For tests only.

The application has no solar code yet. Stage 5 must build it and compare it with
this. Nothing under backend/ may import this module.

Places are (longitude, latitude) in degrees. A sun is a unit vector. `level` is
the sine of the altitude at which night ends: 0 for the true altitude.
"""

import math


def vertical(place):
    """The local vertical. The sun's true altitude there is asin(vertical . sun)."""
    lon, lat = map(math.radians, place)
    return (math.cos(lat) * math.cos(lon), math.cos(lat) * math.sin(lon), math.sin(lat))


def dot(a, b):
    return math.fsum(x * y for x, y in zip(a, b))


def scaled(a, k):
    return tuple(x * k for x in a)


def added(*vectors):
    return tuple(math.fsum(parts) for parts in zip(*vectors))


def unit(a):
    return scaled(a, 1 / math.sqrt(dot(a, a)))


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def altitude(place, sun):
    return math.degrees(math.asin(max(-1.0, min(1.0, dot(vertical(place), sun)))))


def sun_at(place, altitude_deg, azimuth_deg):
    lon, lat = map(math.radians, place)
    alt, az = math.radians(altitude_deg), math.radians(azimuth_deg)
    east = (-math.sin(lon), math.cos(lon), 0.0)
    north = (-math.sin(lat) * math.cos(lon), -math.sin(lat) * math.sin(lon), math.cos(lat))
    return added(
        scaled(east, math.cos(alt) * math.sin(az)),
        scaled(north, math.cos(alt) * math.cos(az)),
        scaled(vertical(place), math.sin(alt)),
    )


def on_line(a, b, share):
    """GeoJSON (RFC 7946) joins two positions by a straight line in longitude and latitude."""
    return (a[0] + (b[0] - a[0]) * share, a[1] + (b[1] - a[1]) * share)


def light(altitudes):
    """The proposed rule: the highest altitude at the stored road points, and nothing else."""
    altitudes = list(altitudes)
    if not altitudes or any(a is None or math.isnan(a) for a in altitudes):
        return "UNKNOWN"
    return "DAYLIGHT" if max(altitudes) > 0 else "NIGHT"


def bent(true_altitude, pressure_hpa=1013.25, temperature_c=12.0, horizon_refraction=0.5667):
    """Apparent altitude of the sun's centre, as NREL's SPA and pvlib calculate it."""
    if true_altitude < -(0.26667 + horizon_refraction):
        return true_altitude
    inner = math.radians(true_altitude + 10.3 / (true_altitude + 5.11))
    strength = pressure_hpa / 1010 * 283 / (273 + temperature_c)
    return true_altitude + strength * 1.02 / (60 * math.tan(inner))


def interior_bound(a, b, level=0.0, parallax=4.4e-5):
    """The most by which sin(altitude) between two neighbouring points can pass `level`
    when it is at or below `level` at both. Derived in the readiness assessment, 4.2.
    """
    lat = max(abs(a[1]), abs(b[1]))
    dlon, dlat = abs(math.radians(b[0] - a[0])), abs(math.radians(b[1] - a[1]))
    smallest = math.cos(math.radians(min(abs(a[1]), abs(b[1]))))
    turn2 = (dlon * smallest) ** 2 + dlat**2
    sideways = dlon * math.sin(math.radians(lat)) * math.sqrt((dlon * smallest) ** 2 + 4 * dlat**2)
    return (sideways + turn2 * (max(level, 0.0) + parallax)) / (8 - turn2)


def worst_sun(a, b, level=0.0):
    """The sun for which both ends sit exactly on `level` and the line between bulges towards it."""
    up_a, up_b = vertical(a), vertical(b)
    middle, chord = added(up_a, up_b), added(up_b, scaled(up_a, -1))
    side = unit(cross(up_a, up_b))
    for axis in (unit(middle), unit(chord)) * 2:  # Removes rounding that would swamp a short edge.
        side = unit(added(side, scaled(axis, -dot(side, axis))))
    along = level * 2 / dot(middle, middle)
    rest = math.sqrt(1 - along**2 * dot(middle, middle))
    suns = [added(scaled(middle, along), scaled(side, sign * rest)) for sign in (1, -1)]
    return max(suns, key=lambda s: dot(vertical(on_line(a, b, 0.5)), s))


def both_ends_in_night(a, b, level=0.0):
    """The worst sun, lowered so that both ends are strictly in night and the middle is not."""
    sun = worst_sun(a, b, level)
    excess = dot(vertical(on_line(a, b, 0.5)), sun) - level
    return unit(added(sun, scaled(vertical(on_line(a, b, 0.5)), -excess / 2)))
