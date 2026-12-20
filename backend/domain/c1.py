"""C1: qualitative winter exposure from a reviewed rules file (PRD 7).

The file holds every cutoff. This module holds none. A rule fires when all its
conditions hold; the strongest tier that fires wins, with no points added up. A
missing required input gives UNKNOWN, and so does a ruleset that could not
evaluate any of its rules: nothing falls through to LOW. Exposure never says
anything about road access.
"""

import hashlib
import json
import math
import operator
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime

from .models import TIER_RANK, AbsenceReason, Exposure, Tier, TraceInput
from .weather import PointWeather, Reading

FORMAT = "ww.rules.v1"
OPERATORS = {"<": operator.lt, "<=": operator.le, ">": operator.gt, ">=": operator.ge}
# Input names approved for the contract (decisions N1 to N3), with their units.
UNITS = {
    "temperature_2m": "°C",
    "dew_point_2m": "°C",
    "precipitation": "mm",
    "snowfall": "cm",
    "dew_point_depression": "°C",
    "temperature_change_3h": "°C",
    "shade_fraction": "fraction",
    "recent_shade_fraction": "fraction",
}
SHADE_INPUTS = ("shade_fraction", "recent_shade_fraction")
MOISTURE_INPUTS = ("precipitation", "snowfall", "dew_point_depression")
ALWAYS_REQUIRED = ("temperature_2m", "dew_point_2m", "precipitation")  # PRD 7.1 availability.
RAISING_TIERS = (Tier.MODERATE, Tier.ELEVATED, Tier.HIGH)
# What a rules file is for. EXPOSURE_NOT_ASSESSED is the owner's exception to
# PRD 7.1 of 18 December 2026: an approved release that holds no rule at all.
RELEASES = ("DRAFT", "EXPOSURE_NOT_ASSESSED", "RULES")
ASSESSED, NOT_ASSESSED = "ASSESSED", "EXPOSURE_NOT_ASSESSED"


class RulesError(ValueError):
    """The rules file is incomplete, inconsistent or not what it claims to be."""


@dataclass(frozen=True)
class Condition:
    input: str
    operator: str
    threshold: float
    unit: str


@dataclass(frozen=True)
class Rule:
    rule_id: str
    tier: Tier
    explanation: str
    when: tuple[Condition, ...]


@dataclass(frozen=True)
class Ruleset:
    ruleset_id: str
    sha256: str
    publishable: bool
    required_inputs: tuple[str, ...]
    optional_inputs: tuple[str, ...]
    rules: tuple[Rule, ...]
    default_rule_id: str
    release: str = "DRAFT"
    # Plain-language limits of the rules, stated beside every result (PRD 7: "show the baseline rule and source limitations").
    limitations: tuple[str, ...] = ()

    @property
    def version(self) -> str:
        return f"{self.ruleset_id}-{self.sha256[:12]}"

    @property
    def exposure_assessment(self) -> str:
        """No rule means nothing was assessed, whatever the file is called."""
        return ASSESSED if self.rules else NOT_ASSESSED


def load_rules(data: bytes, approved: tuple[str, ...] = ()) -> Ruleset:
    """Read and check a rules file. `approved` lists the owner-approved file hashes.

    A file is publishable only if it says so, records who approved it and when,
    and its exact bytes are on the approved list.
    """
    try:
        return _load(json.loads(data), hashlib.sha256(data).hexdigest(), approved)
    except RulesError:
        raise
    except (AttributeError, KeyError, TypeError, ValueError) as error:
        raise RulesError(f"the rules file cannot be read ({type(error).__name__}: {error})") from error


def _load(content: dict, digest: str, approved: tuple[str, ...]) -> Ruleset:
    def need(condition: bool, why: str) -> None:
        if not condition:
            raise RulesError(why)

    need(content["format"] == FORMAT, "unknown rules format")
    required, optional = tuple(content["required_inputs"]), tuple(content["optional_inputs"])
    need(set(required + optional) <= set(UNITS), "an input has no approved name")
    need(not set(required) & set(optional) and len(set(required)) == len(required), "an input is listed twice")
    need(set(ALWAYS_REQUIRED) <= set(required), "temperature, dew point and precipitation are required inputs")

    rules = []
    for entry in content["rules"]:
        rule_id, tier = entry["rule_id"], Tier(entry["tier"])
        need(tier in RAISING_TIERS, f"{rule_id} must raise the tier to MODERATE, ELEVATED or HIGH")
        need(bool(entry["explanation"].strip()), f"{rule_id} has no explanation")
        conditions = tuple(Condition(c["input"], c["operator"], c["threshold"], c["unit"]) for c in entry["when"])
        need(bool(conditions), f"{rule_id} has no condition")
        for c in conditions:
            need(c.input in required + optional, f"{rule_id} uses {c.input}, which the file does not declare")
            need(c.operator in OPERATORS, f"{rule_id} has an unknown operator")
            need(type(c.threshold) in (int, float) and math.isfinite(c.threshold), f"{rule_id} has no usable threshold")
            need(c.unit == UNITS[c.input], f"{rule_id} states {c.input} in {c.unit}, not {UNITS[c.input]}")
        names = {c.input for c in conditions}
        if names & set(SHADE_INPUTS):
            # PRD 7.1: a terrain modifier needs atmospheric context; shade alone never raises a warning.
            need(
                "temperature_2m" in names and bool(names & set(MOISTURE_INPUTS)),
                f"{rule_id} uses shade without a temperature and a moisture or precipitation condition",
            )
        rules.append(Rule(rule_id, tier, entry["explanation"], conditions))

    default = content["default"]["rule_id"]
    ids = [r.rule_id for r in rules] + [default]
    need(len(ids) == len(set(ids)), "rule IDs repeat")

    publishable = content["publishable"]
    need(type(publishable) is bool, "publishable must be true or false")
    release = content.get("release")
    need(release in RELEASES, f"release must be one of {', '.join(RELEASES)}")
    need(publishable == (release != "DRAFT"), "only a DRAFT is unpublishable, and a DRAFT is never publishable")
    if release == "EXPOSURE_NOT_ASSESSED":
        need(not rules, "an EXPOSURE_NOT_ASSESSED release must hold no rule")
    if release == "RULES":
        need(bool(rules), "a RULES release needs rules")
        for entry in content["rules"]:
            need(bool(entry.get("rationale")) and bool(entry.get("falsified_by")),
                 f"{entry['rule_id']} needs a rationale and the observation that would prove it wrong")
    limitations = content.get("limitations", [])
    need(isinstance(limitations, list) and all(isinstance(t, str) and t.strip() for t in limitations),
         "limitations must be a list of sentences")
    if publishable:
        approval = content.get("approval")
        need(isinstance(approval, dict) and bool(approval.get("approved_by")) and bool(approval.get("approved_utc")),
             "a publishable file must record who approved it and when")
        need(digest in approved, "this file is not on the owner-approved list")
    return Ruleset(
        content["ruleset_id"], digest, publishable, required, optional, tuple(rules), default, release, tuple(limitations)
    )


def readings_at(point: PointWeather, passage: datetime, solar_terrain: Mapping | None) -> dict[str, Reading]:
    """Every approved input at one passage, with the source interval or why it is missing."""
    readings = {
        "temperature_2m": point.instant("temperature_2m", passage),
        "dew_point_2m": point.instant("dew_point_2m", passage),
        "precipitation": point.hour_total("precipitation", passage),
        "snowfall": point.hour_total("snowfall", passage),
        "dew_point_depression": point.dew_point_depression(passage),
        "temperature_change_3h": point.temperature_trend(passage),
    }
    absent = {a["field"]: a["reason"] for a in solar_terrain["absent_values"]} if solar_terrain else {}
    for name in SHADE_INPUTS:
        value = solar_terrain[name] if solar_terrain else None
        reason = None if value is not None else absent.get(name, AbsenceReason.SOURCE_UNAVAILABLE.value)
        readings[name] = Reading(value, passage, passage, reason)
    return readings


def evaluate(ruleset: Ruleset, readings: Mapping[str, Reading]) -> Exposure:
    """The strongest tier any rule supports, or UNKNOWN when it cannot be told."""

    def gap(name: str) -> bool:
        """Missing data. Night is not a gap: there is simply no shade to measure."""
        reading = readings[name]
        return reading.value is None and reading.absence != AbsenceReason.NO_DAYLIGHT.value

    used = ruleset.required_inputs + ruleset.optional_inputs
    missing = [f"{readings[n].absence}:{n}" for n in ruleset.required_inputs if gap(n)]
    tests, fired, omitted = [], [], []
    for rule in ruleset.rules:
        results = []
        for c in rule.when:
            reading = readings[c.input]
            met = None if reading.value is None else OPERATORS[c.operator](reading.value, c.threshold)
            results.append(met)
            tests.append(
                {
                    "rule_id": rule.rule_id,
                    "input": c.input,
                    "value": reading.value,
                    "operator": c.operator,
                    "threshold": c.threshold,
                    "unit": c.unit,
                    "met": met,
                    "absence_reason": None if met is not None else reading.absence,
                }
            )
        if any(gap(c.input) for c in rule.when):
            omitted.append(rule.rule_id)
        elif all(results):
            fired.append(rule)

    if not ruleset.rules:
        missing.append("NO_RULES_CONFIGURED")
    elif len(omitted) == len(ruleset.rules):
        missing.append("NO_RULE_COULD_BE_EVALUATED")

    inputs = tuple(_trace_input(name, readings[name]) for name in used)
    common = dict(
        inputs=inputs, omitted_rules=tuple(omitted), threshold_tests=tuple(tests),
        data_timestamp=readings["temperature_2m"].end,
    )
    if missing:
        # Warnings that are independently supported stay visible in the trace.
        return Exposure(
            Tier.UNKNOWN, missing=tuple(missing), rule_ids=tuple(r.rule_id for r in fired),
            factors=tuple(r.explanation for r in fired), **common,
        )
    if not fired:
        return Exposure(Tier.LOW, rule_ids=(ruleset.default_rule_id,), **common)
    strongest = max((r.tier for r in fired), key=TIER_RANK.__getitem__)
    return Exposure(
        strongest, rule_ids=tuple(r.rule_id for r in fired), factors=tuple(r.explanation for r in fired), **common,
    )


def _trace_input(name: str, reading: Reading) -> TraceInput:
    return TraceInput(
        name, reading.value, UNITS[name], reading.start, reading.end,
        None if reading.value is not None else reading.absence,
    )
