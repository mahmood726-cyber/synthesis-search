"""Download the Pyodide runtime (Python for WebAssembly) for the browser-only build.

Pinned to one version, and every file is checked against the SHA-256 that jsDelivr publishes
for that version before it is kept. Pyodide is MPL-2.0 (https://github.com/pyodide/pyodide).
About 13.8 MB in all; they go to dist/app/pyodide/ and are not committed.

    python scripts/fetch_pyodide.py
"""
import base64
import hashlib
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VERSION = "0.26.4"
BASE = f"https://cdn.jsdelivr.net/npm/pyodide@{VERSION}/"
FILES = {   # name: (size in bytes, base64 SHA-256 from data.jsdelivr.com for this version)
    "pyodide.js": (14761, "wAaRB2IdW5QqZZ5zehLndMwEUf6qIlb0ddcuBx2ETsc="),
    "pyodide.asm.js": (1229099, "kZVgZS7T2tNwfLOjlHhdoeBG+xPcDe+hYgWP8jDLfu0="),
    "pyodide.asm.wasm": (10088051, "t+ZqGUJ6VQEKwzZ8G2xkuJP5gm94NBKUX98MMzfzvJQ="),
    "python_stdlib.zip": (2341872, "colFIreRhYudYTrHhrlR2LUJQDXc83YxPqJKRmgQ8zY="),
    "pyodide-lock.json": (106335, "zVC0nelExXkEXhIv6GKLMfnORGN58DLzbAXic9OHZuA="),
}
OUT = ROOT / "dist" / "app" / "pyodide"


def digest(data):
    return base64.b64encode(hashlib.sha256(data).digest()).decode("ascii")


def fetch(out=OUT):
    out.mkdir(parents=True, exist_ok=True)
    for name, (size, want) in FILES.items():
        target = out / name
        if target.exists() and digest(target.read_bytes()) == want:
            continue                      # already here and correct
        request = urllib.request.Request(BASE + name, headers={"User-Agent": "allsearch-build"})
        with urllib.request.urlopen(request, timeout=120) as response:
            data = response.read()
        if len(data) != size or digest(data) != want:
            raise SystemExit(f"{name}: size or checksum does not match the pinned version "
                             f"{VERSION}; nothing was kept")
        target.write_bytes(data)
        print(f"fetched {name} ({len(data) / 1e6:.1f} MB)")
    return out


if __name__ == "__main__":
    print("ready:", fetch())
    sys.exit(0)
