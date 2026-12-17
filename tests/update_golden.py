"""Rewrite the golden fixture response: python -m tests.update_golden

Review the diff. A change here is a change in product behaviour.
"""

import json
from pathlib import Path

from tests.fixtures import two_segment as fx

FOLDER = Path(__file__).parent / "fixtures"
RESPONSE = FOLDER / "two_segment.response.json"
REQUEST = FOLDER / "two_segment.request.json"


def render(content: dict) -> str:
    return json.dumps(content, indent=2) + "\n"


if __name__ == "__main__":
    REQUEST.write_text(render(fx.REQUEST), encoding="utf-8", newline="\n")
    RESPONSE.write_text(render(fx.run()), encoding="utf-8", newline="\n")
    print("Updated golden request and response.")
