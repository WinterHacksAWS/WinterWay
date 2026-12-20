"""Write the AP-02 reference answers: python -m tests.update_pilot [--code-root FOLDER]

Run it once, on the code from before E6 (`git archive de0fdc8` unpacked into FOLDER), so the reference is
the behaviour from before the change. A change to these files is a change to the Shimla-Narkanda trip:
it needs a reason and a reviewer.
"""

import argparse
import sys
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("--code-root", type=Path, help="A folder holding backend/, config/, contracts/ and data/")
args = parser.parse_args()
if args.code_root:
    sys.path.insert(0, str(args.code_root.resolve()))

from backend.api import handler  # noqa: E402

from tests.pilot_cases import FIXTURES, ROOT, render, run  # noqa: E402

root = args.code_root.resolve() if args.code_root else ROOT
assert Path(handler.__file__).resolve().is_relative_to(root), f"backend was imported from {handler.__file__}"
FIXTURES.mkdir(parents=True, exist_ok=True)
for name, answer in run(root / "data", handler.handle).items():
    (FIXTURES / f"{name}.json").write_text(render(answer), encoding="utf-8", newline="\n")
    print(name, answer[0])
print("code from", Path(handler.__file__).resolve().parents[2])
