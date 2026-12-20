"""AP-02, AT-01: the stored Shimla-Narkanda trip gives exactly the answers it gave before E6.

The reference answers in tests/fixtures/pilot/ were written by tests/update_pilot.py from the code of
`de0fdc8`, before any E6 change. Only fields that E6 adds, all optional, may appear now.
"""

import json
import shutil

import pytest

from backend.api import handler
from backend.api.contract import validator
from tests.pilot_cases import CASES, FIXTURES, ROOT, run, without_e6_fields

STORED = ("route", "terrain", "evidence", "live", "replay")


def reference(name: str) -> tuple[int, dict]:
    saved = json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))
    return saved["status"], saved["body"]


@pytest.fixture(scope="module")
def answers():
    return run(ROOT / "data", handler.handle)


def test_the_reference_covers_what_the_plan_asks_for():
    # Both directions, part of the road, a short and a long stay, a delay, and a trip past the forecast.
    assert len(CASES) >= 6
    names = {p.stem for p in FIXTURES.glob("*.json")}
    assert names == {"context", *CASES}
    past = reference("past-the-forecast")[1]
    assert any("OUTSIDE_DATA_COVERAGE" in r for m in past["missing"] for r in m["reasons"])
    assert reference("reverse-direction")[1]["outbound"]["direction"] == "DECREASING_CHAINAGE"
    assert reference("delayed")[1]["normalized_inputs"]["selected_delay_min"] == 60


@pytest.mark.parametrize("name", ["context", *CASES])
def test_the_answer_is_unchanged(answers, name):
    status, body = answers[name]
    kind = "context" if name == "context" else "assess"
    assert (status, without_e6_fields(kind, body)) == reference(name)
    validator("ContextResponse" if kind == "context" else "AssessResponse").validate(body)


def test_the_context_id_is_unchanged(answers):
    assert answers["context"][1]["context_id"] == reference("context")[1]["context_id"]


def test_it_works_without_any_area_data(tmp_path):
    """With data/areas deleted, the stored trip is exactly the same."""
    for folder in STORED:
        shutil.copytree(ROOT / "data" / folder, tmp_path / folder)
    assert not (tmp_path / "areas").exists()
    for name, (status, body) in run(tmp_path, handler.handle).items():
        kind = "context" if name == "context" else "assess"
        assert (status, without_e6_fields(kind, body)) == reference(name), name
