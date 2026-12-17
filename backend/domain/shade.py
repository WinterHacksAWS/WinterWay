"""Daylight and terrain shade for one segment at one passage (PRD 5.2, contract SolarTerrain).

`light` is decided by the highest sun altitude across every stored road point.
Shade is estimated at the road samples, about 250 m apart. A shade label is a
geometric estimate of whether direct sun could reach the road. It says nothing
about ice, snow or wetness.

Two policies are not decided by the owner. Weak (patched) terrain is used and
its share reported (D4). A segment with a sample inside a listed tunnel has no
shade value (D5), unless a ShadeConfig chooses otherwise.
"""

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta

from .models import AbsenceReason as Reason
from .solar import Sun, sun_at

RECENT_OFFSETS = tuple(timedelta(minutes=m) for m in (0, 15, 30, 45))
TUNNEL_POLICIES = (None, "EXCLUDE", "UNKNOWN")


@dataclass(frozen=True)
class ShadeConfig:
    """Choices that change shade. Its version is recorded in every trace."""

    tunnel_policy: str | None = None  # None until the owner decides D5.
    solar_method: str = "meeus-true-topocentric-1"

    def __post_init__(self):
        if self.tunnel_policy not in TUNNEL_POLICIES:
            raise ValueError(f"unknown tunnel policy {self.tunnel_policy!r}")

    @property
    def version(self) -> str:
        return f"shade-1:{self.solar_method}:tunnels-{(self.tunnel_policy or 'undecided').lower()}"


@dataclass(frozen=True)
class SegmentGeometry:
    """What the sun calculation needs to know about one segment."""

    points: tuple[tuple[float, float], ...]  # every stored road point, (lon, lat)
    midpoint: tuple[float, float]
    samples: tuple  # TerrainSample-like, or empty when no terrain is loaded
    sample_count: int  # road samples of the segment, known even without terrain
    tunnels: tuple[tuple[int, int], ...] = ()  # (from_mm, to_mm) of listed tunnels
    terrain_version: str | None = None


def horizon_at(angles: Sequence[float | None], azimuth: float) -> float | None:
    """The obstruction angle between bins, wrapping through north. None if a bin is missing."""
    step = 360 / len(angles)
    position = (azimuth % 360) / step
    low = math.floor(position) % len(angles)
    share = position - math.floor(position)
    first, second = angles[low], angles[(low + 1) % len(angles)]
    if first is None or (share and second is None):
        return None
    return first if not share else first * (1 - share) + second * share


def _usable(sample) -> bool:
    return sample.height_m is not None and all(a is not None for a in sample.horizon_deg)


def _in_tunnel(sample, tunnels) -> bool:
    return any(start <= sample.chainage_mm <= end for start, end in tunnels)


def solar_terrain(
    geometry: SegmentGeometry,
    passage: datetime,
    config: ShadeConfig = ShadeConfig(),
    sun: Callable[[datetime], Sun] = sun_at,
) -> dict:
    """The contract's SolarTerrain object. Every null carries its reason."""
    absent: dict[str, tuple[Reason, str]] = {}
    out = {
        "light": "UNKNOWN",
        "sun_altitude_deg": None,
        "sun_azimuth_deg": None,
        "maximum_sun_altitude_deg": None,
        "shade_fraction": None,
        "recent_shade_fraction": None,
        "daylight_length_m": None,
        "samples_total": geometry.sample_count or None,
        "samples_valid": None,
        "weak_terrain_fraction": None,
        "terrain_version": geometry.terrain_version,
        "shade_config_version": config.version,
    }

    def missing(reason: Reason, detail: str, *fields: str) -> None:
        for field in fields:
            out[field] = None
            absent[field] = (reason, detail)

    if not geometry.sample_count:
        missing(Reason.SOURCE_UNAVAILABLE, "The segment has no road samples.", "samples_total")

    samples, excluded_mm = list(geometry.samples), 0
    if geometry.terrain_version is None:
        missing(Reason.SOURCE_UNAVAILABLE, "No terrain is loaded.", "terrain_version", "samples_valid", "weak_terrain_fraction")
        samples = []
    else:
        in_tunnel = [s for s in samples if _in_tunnel(s, geometry.tunnels)]
        if config.tunnel_policy == "EXCLUDE":
            excluded_mm = sum(s.weight_mm for s in in_tunnel)
            samples = [s for s in samples if s not in in_tunnel]
        usable = [s for s in samples if _usable(s) and (config.tunnel_policy == "EXCLUDE" or s not in in_tunnel)]
        out["samples_valid"] = len(usable)
        if usable:
            weak = sum(s.weight_mm for s in usable if s.patched)
            out["weak_terrain_fraction"] = weak / sum(s.weight_mm for s in usable)
        else:
            missing(Reason.TERRAIN_SAMPLES_INVALID, "No road sample has a usable horizon.", "weak_terrain_fraction")

    if config.tunnel_policy == "EXCLUDE" and geometry.terrain_version is not None:
        out["excluded_tunnel_length_m"] = excluded_mm / 1000
    tunnel_blocks = geometry.terrain_version is not None and config.tunnel_policy != "EXCLUDE" and any(
        _in_tunnel(s, geometry.tunnels) for s in samples
    )

    try:
        now = sun(passage)
        altitude, azimuth = now.at(*geometry.midpoint)
        highest = max(now.at(*p)[0] for p in geometry.points)
    except (ValueError, OverflowError) as error:
        detail = f"The sun position could not be calculated ({type(error).__name__})."
        missing(
            Reason.SOLAR_CALCULATION_UNAVAILABLE, detail, "sun_altitude_deg", "sun_azimuth_deg",
            "maximum_sun_altitude_deg", "daylight_length_m", "shade_fraction", "recent_shade_fraction",
        )
        return _finish(out, absent)

    out.update(sun_altitude_deg=altitude, sun_azimuth_deg=azimuth, maximum_sun_altitude_deg=highest)
    out["light"] = "DAYLIGHT" if highest > 0 else "NIGHT"

    def shade_at(instant: datetime):
        """(status, shaded length, daylight length) over the samples at one instant."""
        then = sun(instant)
        shaded = daylight = 0
        for s in samples:
            height, bearing = then.at(s.lon, s.lat)
            if height <= 0:
                continue  # Night at this sample.
            obstruction = horizon_at(s.horizon_deg, bearing) if _usable(s) else None
            if obstruction is None:
                return "INVALID", 0, 0
            daylight += s.weight_mm
            shaded += s.weight_mm if height <= obstruction else 0
        return ("DAY" if daylight else "NIGHT"), shaded, daylight

    if geometry.terrain_version is None:
        fields = ["shade_fraction", "recent_shade_fraction"]
        if out["light"] == "NIGHT":
            missing(Reason.NO_DAYLIGHT, "Night at every stored road point.", "shade_fraction")
            out["daylight_length_m"] = 0
            fields = ["recent_shade_fraction"]
        else:
            fields.append("daylight_length_m")
        missing(Reason.SOURCE_UNAVAILABLE, "No terrain is loaded.", *fields)
        return _finish(out, absent)

    blocked = None
    if tunnel_blocks:
        blocked = "A road sample lies in a listed tunnel and tunnel treatment is undecided (D5)."
    elif not out["samples_valid"]:
        blocked = "No road sample has a usable horizon."

    status, shaded, daylight = ("INVALID", 0, 0) if blocked else shade_at(passage)
    invalid_detail = blocked or "A road sample in daylight has no usable horizon."
    if out["light"] == "NIGHT":
        out["daylight_length_m"] = 0
        missing(Reason.NO_DAYLIGHT, "Night at every stored road point.", "shade_fraction")
    elif status == "DAY":
        out["daylight_length_m"] = daylight / 1000
        out["shade_fraction"] = shaded / daylight
    elif status == "NIGHT":
        missing(
            Reason.NO_SAMPLE_IN_DAYLIGHT, "A stored road point is in daylight, but no road sample is.",
            "shade_fraction", "recent_shade_fraction", "daylight_length_m",
        )
        return _finish(out, absent)
    else:
        missing(Reason.TERRAIN_SAMPLES_INVALID, invalid_detail, "shade_fraction", "recent_shade_fraction", "daylight_length_m")
        return _finish(out, absent)

    fractions = []
    for offset in RECENT_OFFSETS:
        status, shaded, daylight = ("INVALID", 0, 0) if blocked else shade_at(passage - offset)
        if status == "INVALID":
            missing(Reason.TERRAIN_SAMPLES_INVALID, invalid_detail, "recent_shade_fraction")
            return _finish(out, absent)
        if status == "DAY":
            fractions.append(shaded / daylight)
    if fractions:
        out["recent_shade_fraction"] = math.fsum(fractions) / len(fractions)
    else:
        missing(Reason.NO_DAYLIGHT, "No road sample had daylight at the passage or in the 45 minutes before it.", "recent_shade_fraction")
    return _finish(out, absent)


def _finish(out: dict, absent: dict) -> dict:
    out["absent_values"] = [
        {"field": field, "reason": absent[field][0].value, "detail": absent[field][1]}
        for field in out
        if field in absent and out[field] is None
    ]
    return out
