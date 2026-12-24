#!/usr/bin/env python3
"""Check that every Agent E2 flow and step that PCM names exists (R-REPO-015, T-REPO-015a).

    python3 tools/check_flow_references.py [--agent-e2 ../agent-e2]

Reads three forms. (1) The `flow` field of a chain link in the demo data and the code: "vm-slow", "vm-slow, step 3.3",
"vm-slow, steps 3.1 to 3.3" or "vm-slow, step 3.3: storage". Any other value is a problem. (2) A sentence that names a flow and a
step: "step 2.1 of Agent E2's `vm-slow` flow", "`cluster-slow` flow, step 3.1". (3) Every other name that ends in -slow, because the
object and technology flows of Agent E2 end so. A flow is a file of agent-e2's ai-knowledge/, named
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
# A story of the demo data has a `flow` line of its own, which is a sentence: "NOC escalates ...". It starts with no flow name.
FIELD = re.compile(rf"""(?P<own>^[ ]*)?\bflow["']?: (?P<quote>["'])(?P<value>.*?)(?P=quote)""", re.M)
VALUE = re.compile(rf"({FLOW})(?:, steps? ({NUMBERS})(?:: .+)?)?")
FLOW_FIRST = re.compile(rf"`?\b({FLOW})`? flow, steps? ({NUMBERS})")
STEP_FIRST = re.compile(rf"\bsteps? ({NUMBERS}) of (?:Agent E2's |the )?`?({FLOW})`? flow")
NAME = re.compile(r"(?<![\w-])[a-z0-9]+(?:-[a-z0-9]+)*-slow(?![\w-])")
STEP = re.compile(r"^(\d+(?:\.\d+)+|\d+(?=\. ))\.? ", re.M)


def references(text: str) -> tuple[list[tuple[str, list[str]]], list[str]]:
    """([(flow, [step numbers])], [values of a `flow` field in no known form]) of the text."""
    found, unread, read = [], [], []
    for m in FIELD.finditer(text):
        value = VALUE.fullmatch(m["value"])
        if value:
            found.append((value[1], value[2] or ""))
        elif m["own"] is None or re.match(FLOW, m["value"]):
            unread.append(m["value"])
        else:
            continue
        read.append(m.span())
    for pattern, flow, steps in ((FLOW_FIRST, 1, 2), (STEP_FIRST, 2, 1)):
        for m in pattern.finditer(text):
            if not any(a <= m.start() < b for a, b in read):
                found.append((m[flow], m[steps]))
                read.append(m.span())
    found += [(m[0], "") for m in NAME.finditer(text) if not any(a <= m.start() < b for a, b in read)]
    return [(flow, re.findall(r"\d+(?:\.\d+)*", steps)) for flow, steps in found], unread


def steps_of(text: str) -> set[str]:
    """The step numbers of a flow file."""
    checks = re.search(r"^## Checks.*?$(.*?)(?=^## |\Z)", text, re.M | re.S)
    return set(STEP.findall(checks[1])) if checks else set()


def problems(text: str, flows: dict[str, set[str]]) -> list[str]:
    found, unread = references(text)
    out = [f'has the flow "{value}", which is not in the form "vm-slow, step 3.3"' for value in unread]
    for flow, steps in found:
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
        count += sum(map(len, references(text)))
        bad += [f"{path.relative_to(ROOT)} {message}" for message in problems(text, flows)]
    print("\n".join([*bad, f"{count} references to flows of Agent E2, {len(bad)} problem(s)"]))
    return 1 if bad or not count else 0


if __name__ == "__main__":
    sys.exit(main())
