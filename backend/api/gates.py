"""Owner release gates, read from config/release_gates.json.

Kept apart from context.py and boundary.py so both can check them.
"""

from backend.resources import load_json


def public_not_assessed_allowed() -> bool:
    """May an EXPOSURE_NOT_ASSESSED release be served publicly?

    Owner condition of 18 December 2026: not until a public frontend that
    prominently displays the exposure notice is built and tested. Both flags
    must be exactly true; anything else keeps the gate closed.
    """
    gate = load_json("config", "release_gates.json")["exposure_not_assessed_public"]
    return gate.get("open") is True and gate.get("frontend_disclosure_verified") is True


def any_route_allowed() -> bool:
    """May trips between any two places of a supported area be served (E6, AR-19)?

    Closed until the owner opens it, after AT-01 to AT-22 pass. Only exactly true opens it; a missing
    gate is closed. While closed, the context does not mention the area and the new operations answer
    AREA_UNAVAILABLE, so the website shows today's planner.
    """
    gate = load_json("config", "release_gates.json").get("any_route_public", {})
    return isinstance(gate, dict) and gate.get("open") is True
