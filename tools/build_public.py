#!/usr/bin/env python3
"""Builds the public demo from PCM's own files, with no hand edit (R-PUBLIC-002, DESIGN-32).

    python3 tools/build_public.py [--out build/public]

The build is the folder Vercel deploys: PCM's `pcm/` folder (without its tests, screenshots, README and any live file), the entry
and settings in the root (api/index.py, vercel.json, requirements.txt), and MANIFEST.json, the SHA-256 of every file. The same commit gives the same files.
A file of the live demo (a path with a `live` part, R-LIVE-001) is left out, so the public mode has nothing live to load.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENTRY_FILES = ("api/index.py", "vercel.json", "requirements.txt")
LEFT_OUT_DIRS = {"tests", "screenshots", "__pycache__"}
# The live demo's files: a folder named live, or a file whose name starts with live (live.py, live_reader.js, live.html).
LIVE = re.compile(r"(^|/)live([_.-][^/]*)?(/|$)", re.I)


def is_live(rel: str) -> bool:
    return bool(LIVE.search(rel))


def sources(root: Path = ROOT) -> list[tuple[str, Path]]:
    """(path in the build, source file), sorted."""
    out = []
    for f in sorted((root / "pcm").rglob("*")):
        rel = f.relative_to(root).as_posix()
        if not f.is_file() or LEFT_OUT_DIRS & set(rel.split("/")) or f.suffix == ".pyc" or f.name == "README.md" or is_live(rel):
            continue
        out.append((rel, f))
    for name in ENTRY_FILES:  # the Vercel entry and settings, in the root because Vercel finds a function there
        if (root / name).is_file():
            out.append((name, root / name))
    return out


def build(out: Path, root: Path = ROOT) -> dict:
    if out.exists():
        shutil.rmtree(out)
    manifest = {}
    for rel, src in sources(root):
        dest = out / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        data = src.read_bytes()
        dest.write_bytes(data)
        manifest[rel] = hashlib.sha256(data).hexdigest()
    (out / "MANIFEST.json").write_text(json.dumps(manifest, indent=1, sort_keys=True) + "\n")
    return manifest


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=ROOT / "build/public")
    ap.add_argument("--root", type=Path, default=ROOT, help="the PCM repository to build from")
    args = ap.parse_args()
    manifest = build(args.out, args.root)
    print(f"Public demo built: {len(manifest)} files in {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
