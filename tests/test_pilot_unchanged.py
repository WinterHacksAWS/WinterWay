"""AP-02, AT-01: the stored Shimla-Narkanda trip gives exactly the answers it gave before E6.

The reference answers in tests/fixtures/pilot/ were written by tests/update_pilot.py from the code of
`de0fdc8`, before any E6 change. Only fields that E6 adds, all optional, may appear now.

They were recorded under the rule-free release of D1, E2 and E3, so they are checked under that release:
the owner's later rules (20 December 2026) change the exposure grades on purpose, and E6 must not. For the same reason
they are checked with the 48-hour window of that time, which E9 made longer.
"""

import json

import pytest

from backend.api import handler
from backend.api.contract import validator
from tests.conftest import serve_not_assessed, use_earlier_window
from tests.pilot_cases import CASES, FIXTURES, comparable, run, stored_data


def reference(name: str) -> tuple[int, dict]:
    saved = json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))
    return saved["status"], saved["body"]


@pytest.fixture(scope="module")
def answers(tmp_path_factory):
    with pytest.MonkeyPatch.context() as patch:
        serve_not_assessed(patch)
        use_earlier_window(patch)
        return run(stored_data(tmp_path_factory.mktemp("pilot")), handler.handle)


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
    expected_status, expected = reference(name)
    assert (status, comparable(kind, body)) == (expected_status, comparable(kind, expected))
    validator("ContextResponse" if kind == "context" else "AssessResponse").validate(body)


def test_the_context_id_is_unchanged(answers):
    assert answers["context"][1]["context_id"] == reference("context")[1]["context_id"]


def test_it_works_without_any_area_data(tmp_path, not_assessed_release, earlier_window):
    """With data/areas deleted, the stored trip is exactly the same."""
    data = stored_data(tmp_path)
    assert not (data / "areas").exists()
    for name, (status, body) in run(data, handler.handle).items():
        kind = "context" if name == "context" else "assess"
        expected_status, expected = reference(name)
        assert (status, comparable(kind, body)) == (expected_status, comparable(kind, expected)), name
