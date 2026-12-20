"""Rule review evidence for a C1 rules file: python -m scripts.rule_review [rules.json] [--out report.md]

PRD 7.1 asks, for every HIGH rule, for an example that fires, a near-identical
one just outside the boundary, one with a missing input, and what changes if
shade is removed. This script builds those cases for EVERY rule in a file,
runs them through the real evaluator (backend.domain.c1.evaluate) and checks
that each behaves as its conditions say. It contains no threshold: every value
comes from the file under review, moved by one step of the provider's
reporting resolution.

Default file: config/c1_ruleset.json (the owner's three weather levels since 20 December 2026).
"""

import argparse
import json
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

from backend.domain.c1 import SHADE_INPUTS, UNITS, evaluate, load_rules
from backend.domain.models import Tier
from backend.domain.weather import Reading

ROOT = Path(__file__).resolve().parents[1]
# One step of the resolution in which each input is reported (Open-Meteo: one
# decimal for temperature and precipitation, two for snowfall). Shade fractions
# are computed, so a hundredth is used. These are display resolutions, not cutoffs.
STEP = {
    "temperature_2m": 0.1, "dew_point_2m": 0.1, "dew_point_depression": 0.1, "temperature_change_3h": 0.1,
    "precipitation": 0.1, "snowfall": 0.01, "shade_fraction": 0.01, "recent_shade_fraction": 0.01,
}
_T = datetime(2000, 1, 1, tzinfo=UTC)  # a fixed, obviously synthetic instant


def _reading(value, absence=None) -> Reading:
    return Reading(value, _T - timedelta(hours=1), _T, absence)


def firing_value(op: str, threshold: float, step: float) -> float:
    """The value nearest the boundary that still satisfies the condition."""
    return {"<": threshold - step, "<=": threshold, ">": threshold + step, ">=": threshold}[op]


def outside_value(op: str, threshold: float, step: float) -> float:
    """The value nearest the boundary that no longer satisfies it."""
    return {"<": threshold, "<=": threshold + step, ">": threshold, ">=": threshold - step}[op]


def _base(rule) -> dict:
    """Every input present; the rule's own inputs at their firing values.

    Inputs the rule does not test are present with the value 0. Other rules may
    then fire too; the report shows the leading tier beside whether this rule
    fired.
    """
    values = {name: _reading(0.0) for name in UNITS}
    for c in rule.when:
        values[c.input] = _reading(round(firing_value(c.operator, c.threshold, STEP[c.input]), 6))
    return values


def _run(ruleset, readings, rule_id) -> dict:
    exp = evaluate(ruleset, readings)
    return {"tier": exp.tier.value, "rule_fired": rule_id in exp.rule_ids,
            "rule_omitted": rule_id in exp.omitted_rules, "missing": list(exp.missing)}


def _approved_list() -> tuple[str, ...]:
    listed = json.loads((ROOT / "config" / "approved_rulesets.json").read_text(encoding="utf-8"))
    return tuple(listed["approved_sha256"])


def review(data: bytes, approved: tuple[str, ...] | None = None) -> dict:
    """`approved` defaults to the owner-approved hashes in config/approved_rulesets.json."""
    ruleset = load_rules(data, _approved_list() if approved is None else approved)
    content = json.loads(data)
    out = {"ruleset_id": ruleset.ruleset_id, "version": ruleset.version, "publishable": ruleset.publishable,
           "approval": content.get("approval"), "rules": [], "problems": []}
    for rule in ruleset.rules:
        cases = []
        base = _base(rule)
        fire = _run(ruleset, base, rule.rule_id)
        cases.append({"case": "fires", "change": "every condition at the value nearest its boundary that still holds", **fire})
        if not fire["rule_fired"]:
            out["problems"].append(f"{rule.rule_id}: does not fire at its own boundary values")
        for c in rule.when:
            outside = dict(base)
            v = round(outside_value(c.operator, c.threshold, STEP[c.input]), 6)
            outside[c.input] = _reading(v)
            r = _run(ruleset, outside, rule.rule_id)
            cases.append({"case": "just outside", "change": f"{c.input} = {v} {c.unit} (rule: {c.operator} {c.threshold})", **r})
            if r["rule_fired"]:
                out["problems"].append(f"{rule.rule_id}: still fires with {c.input} just outside its boundary")
        for name in sorted({c.input for c in rule.when}):
            gone = dict(base)
            gone[name] = _reading(None, "MISSING_HOUR")
            r = _run(ruleset, gone, rule.rule_id)
            cases.append({"case": "missing input", "change": f"{name} missing (MISSING_HOUR)", **r})
            if r["rule_fired"] or not r["rule_omitted"]:
                out["problems"].append(f"{rule.rule_id}: not switched off when {name} is missing")
            if name in ruleset.required_inputs and r["tier"] != Tier.UNKNOWN.value:
                out["problems"].append(f"{rule.rule_id}: missing required {name} did not give UNKNOWN")
        shade = [c for c in rule.when if c.input in SHADE_INPUTS]
        if shade:
            no_shade = dict(base)
            for c in shade:
                no_shade[c.input] = _reading(round(outside_value(c.operator, c.threshold, STEP[c.input]), 6))
            r = _run(ruleset, no_shade, rule.rule_id)
            cases.append({"case": "shade removed", "change": "every shade condition just outside its boundary", **r})
        elif rule.tier == Tier.HIGH:
            cases.append({"case": "shade removed", "change": "rule has no shade condition; shade cannot change it", **fire})
        out["rules"].append({"rule_id": rule.rule_id, "tier": rule.tier.value, "explanation": rule.explanation,
                             "conditions": [f"{c.input} {c.operator} {c.threshold} {c.unit}" for c in rule.when],
                             "rationale": next((r.get("rationale") for r in content["rules"] if r["rule_id"] == rule.rule_id), None),
                             "falsified_by": next((r.get("falsified_by") for r in content["rules"] if r["rule_id"] == rule.rule_id), None),
                             "cases": cases})
        if rule.tier == Tier.HIGH and not out["rules"][-1]["rationale"]:
            out["problems"].append(f"{rule.rule_id}: HIGH rule has no dated rationale")
    return out


def markdown(result: dict) -> str:
    lines = [f"# Rule review: {result['ruleset_id']}", "",
             f"Version `{result['version']}`. Publishable: {result['publishable']}. Approval: {result['approval'] or 'none'}.", ""]
    if not result["rules"]:
        lines.append("The file has no rules, so every segment is UNKNOWN (NO_RULES_CONFIGURED). Nothing to review.")
    for r in result["rules"]:
        lines += [f"## {r['rule_id']} ({r['tier']})", "", r["explanation"], "",
                  "Conditions: " + "; ".join(r["conditions"]), "",
                  f"Why this cutoff: {r['rationale'] or 'NOT GIVEN'}", f"What would prove it wrong: {r['falsified_by'] or 'NOT GIVEN'}", "",
                  "| Case | Change | Leading tier | This rule fired | Switched off |", "|---|---|---|---|---|"]
        lines += [f"| {c['case']} | {c['change']} | {c['tier']} | {c['rule_fired']} | {c['rule_omitted']} |" for c in r["cases"]]
        lines.append("")
    lines += ["## Problems", ""] + ([f"- {p}" for p in result["problems"]] or ["None."])
    return "\n".join(lines) + "\n"


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("rules", nargs="?", default=str(ROOT / "config" / "c1_ruleset.json"))
    parser.add_argument("--out")
    args = parser.parse_args(argv)
    result = review(Path(args.rules).read_bytes())
    text = markdown(result)
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8", newline="\n")
    print(text)
    return 1 if result["problems"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
