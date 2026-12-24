#!/usr/bin/env python3
"""Check that every Agent E2 flow and step that PCM names exists (R-REPO-015, T-REPO-015a).

    python3 tools/check_flow_references.py [--agent-e2 ../agent-e2]

Reads the `flow` fields of the demo data and the code, such as "vm-slow, step 3.3", and the sentences of the documents, such as
"step 2.1 of Agent E2's `vm-slow` flow" and "`cluster-slow` flow, step 3.1". A flow is a file of agent-e2's ai-knowledge/, named
without its folder. Its steps are the numbers at the start of a line in its Checks section.
Exit 0: pass. Exit 1: a problem. Exit 2: agent-e2 cannot be read, so nothing was checked.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILES = ("pcm/**/*.py", "pcm/**/*.js", "pcm/**/*.yaml", "pcm/**/*.md", "spec/**/*.md", "*.md")
FLOW = r"[a-z0-9]+(?:-[a-z0-9]+)+"
NUMBERS = r"\d+(?:\.\d+)*(?:(?:, | and | to )\d+(?:\.\d+)*)*"
FIELD = re.compile(rf"""\bflow["']?: ["']({FLOW})(?:, steps? ({NUMBERS})[^"']*)?["']""")
FLOW_FIRST = re.compile(rf"`?\b({FLOW})`? flow, steps? ({NUMBERS})")
STEP_FIRST = re.compile(rf"\bsteps? ({NUMBERS}) of (?:Agent E2's )?`?({FLOW})`? flow")
STEP = re.compile(r"^(\d+(?:\.\d+)+|\d+(?=\. ))\.? ", re.M)


def references(text: str) -> list[tuple[str, list[str]]]:
    """[(flow, [step numbers])] named in the text."""
    found = [(m[1], m[2] or "") for m in FIELD.finditer(text)]
    found += [(m[1], m[2]) for m in FLOW_FIRST.finditer(text)]
    found += [(m[2], m[1]) for m in STEP_FIRST.finditer(text)]
    return [(flow, re.findall(r"\d+(?:\.\d+)*", steps)) for flow, steps in found]


def steps_of(text: str) -> set[str]:
    """The step numbers of a flow file."""
    checks = re.search(r"^## Checks.*?$(.*?)(?=^## |\Z)", text, re.M | re.S)
    return set(STEP.findall(checks[1])) if checks else set()


def problems(text: str, flows: dict[str, set[str]]) -> list[str]:
    out = []
    for flow, steps in references(text):
        if flow not in flows:
            out.append(f"names the flow {flow}, which Agent E2 does not have")
        else:
            out += [f"names step {n} of {flow}, which has no such step" for n in steps if n not in flows[flow]]
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--agent-e2", type=Path, default=ROOT.parent / "agent-e2", help="a clone of agent-e2")
    knowledge = ap.parse_args().agent_e2 / "ai-knowledge"
    flows = {p.stem: steps_of(p.read_text(encoding="utf-8")) for p in knowledge.rglob("*.md")}
    if not flows:
        print(f"ERROR: no knowledge file under {knowledge}: nothing was checked")
        return 2
    count, bad = 0, []
    for path in sorted({p for pattern in FILES for p in ROOT.glob(pattern)}):
        text = path.read_text(encoding="utf-8")
        count += len(references(text))
        bad += [f"{path.relative_to(ROOT)} {message}" for message in problems(text, flows)]
    print("\n".join([*bad, f"{count} references to flows of Agent E2, {len(bad)} problem(s)"]))
    return 1 if bad or not count else 0


if __name__ == "__main__":
    sys.exit(main())
