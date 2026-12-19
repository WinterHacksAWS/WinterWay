"""Stage the website for the Lambda web server: build/web = infra/web-lambda/handler.mjs + frontend/dist as site/.

Compressible files also get a .gz copy, which the server sends to browsers that accept gzip.
Build the website first (npm run build in frontend/, with VITE_API_BASE set).

    python -m scripts.build_web_lambda
"""

from __future__ import annotations

import gzip
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "frontend" / "dist"
OUT = ROOT / "build" / "web"
COMPRESS = {".html", ".js", ".mjs", ".css", ".json", ".svg", ".wasm", ".onnx", ".txt", ".webmanifest"}


def main() -> int:
    if not (DIST / "index.html").is_file() or not (DIST / "fog-camera" / "index.html").is_file():
        print("frontend/dist is missing a page: run npm run build in frontend/ first", file=sys.stderr)
        return 1
    if OUT.exists():
        shutil.rmtree(OUT)
    shutil.copytree(DIST, OUT / "site")
    shutil.copy2(ROOT / "infra" / "web-lambda" / "handler.mjs", OUT / "handler.mjs")
    for f in list((OUT / "site").rglob("*")):
        if f.is_file() and f.suffix.lower() in COMPRESS:
            data = gzip.compress(f.read_bytes(), compresslevel=9, mtime=0)
            if len(data) < f.stat().st_size * 0.9:
                (f.parent / (f.name + ".gz")).write_bytes(data)
    files = [f for f in OUT.rglob("*") if f.is_file()]
    print(f"build/web: {len(files)} files, {sum(f.stat().st_size for f in files) / 1e6:.1f} MB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
