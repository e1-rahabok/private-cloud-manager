#!/usr/bin/env python3
"""Check of the public demo's build (R-PUBLIC-001 T-PUBLIC-001b, R-PUBLIC-002 T-PUBLIC-002a, R-PUBLIC-004).

    python3 tools/check_public_build.py [--workspace ../private-cloud-workspace]

Fails when:
- two builds of one commit differ (R-PUBLIC-002);
- a page of the PCM server, or a file PCM reads, is missing from the build (R-PUBLIC-002);
- the build holds a live file, the live API's address or a VCF Operations setting outside deployment.py (R-PUBLIC-004);
- the workspace's checks for lab addresses and secrets find one in the build (R-PUBLIC-001, R-WS-010, R-WS-011);
- the build, started in public mode, answers a route differently from the lab server except the live ones, answers a live
  route, or sends no noindex (R-PUBLIC-001, R-PUBLIC-004).
Exit 0: pass. Exit 1: a problem. Exit 2: the workspace's tools cannot be read, so the address and secret checks did not run.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import build_public  # noqa: E402

NOW = quote("2026-10-19T10:05:00+08:00")
ALLOWED_TO_NAME_LIVE = {"pcm/core/deployment.py"}  # the file that keeps the live parts out names them
LIVE_NAMES = ("PCM_VCFOPS_", "/api/live")
PROBES = ["/exec", "/noc", "/noc/wall", "/noc/alerts", "/noc/shift", "/l2", "/l2/monitor/compute/estate/performance", "/capacity",
          "/capacity/clusters", "/capacity/demand", "/capacity/what-if", "/capacity/plan", "/capacity/waste", "/docs",
          "/docs/threshold/th-cluster-perf-red", "/demo/switcher.js", "/agent-e2/panel.js", "/agent-e2/panel.css",
          "/api/exec/summary", "/api/noc/wall", "/api/l2/tree", "/api/capacity/week", "/api/docs", "/nothing-here"]
LIVE_PROBES = ["/live", "/live/l2", "/live/l2/monitor/compute/estate/performance", "/api/live/l2/", "/api/live/l2/tree"]


def load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Running:
    """PCM started from a folder, in a mode."""

    def __init__(self, cwd: Path, mode: str):
        self.port = free_port()
        env = {**os.environ, "PCM_DEPLOYMENT_MODE": mode, "PCM_DB": ":memory:"}
        for k in [k for k in env if k.upper().startswith(("PCM_VCFOPS_", "PCM_VCF_OPS_"))]:
            del env[k]
        self.proc = subprocess.Popen([sys.executable, "-m", "pcm.core.server", "--port", str(self.port)], cwd=cwd, env=env,
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(100):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{self.port}/exec", timeout=2)  # nosec B310 (address is the local build under check, an http address built in the tool)
                break
            except urllib.error.HTTPError:
                break
            except OSError:
                time.sleep(0.2)

    def get(self, path: str) -> tuple[int, dict]:
        url = f"http://127.0.0.1:{self.port}{path}" + (("&" if "?" in path else "?") + "now=" + NOW if path.startswith("/api/") else "")
        try:
            with urllib.request.urlopen(url, timeout=30) as r:  # nosec B310 (address is the local build under check, an http address built in the tool)
                return r.status, dict(r.headers)
        except urllib.error.HTTPError as e:
            return e.code, dict(e.headers)

    def stop(self):
        self.proc.terminate()
        self.proc.wait(10)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--workspace", type=Path, default=Path(os.environ.get("WORKSPACE_DIR") or ROOT.parent / "private-cloud-workspace"))
    ap.add_argument("--root", type=Path, default=ROOT, help="the PCM repository to check (a copy, in the check's own test)")
    ap.add_argument("--no-probe", action="store_true", help="skip the started servers (the check's own test)")
    args = ap.parse_args()
    root = args.root
    problems: list[str] = []
    with tempfile.TemporaryDirectory() as tmp:
        one, two = Path(tmp) / "one", Path(tmp) / "two"
        m1, m2 = build_public.build(one, root), build_public.build(two, root)
        if m1 != m2:
            problems.append("two builds of one commit differ: " + ", ".join(sorted(k for k in set(m1) | set(m2) if m1.get(k) != m2.get(k))[:5]))
        # every page of the PCM server is in the build
        sources = {rel for rel, _ in build_public.sources(root)}
        for f in sorted((root / "pcm").glob("*/pages/**/*")):
            rel = f.relative_to(root).as_posix()
            if f.is_file() and not build_public.is_live(rel) and rel not in m1:
                problems.append(f"{rel} is a page of PCM and is missing from the build")
        for rel in sorted(sources):
            if rel not in m1:
                problems.append(f"{rel} is missing from the build")
        for rel in m1:
            if build_public.is_live(rel):
                problems.append(f"{rel}: a live file is in the build (R-PUBLIC-004)")
            elif rel not in ALLOWED_TO_NAME_LIVE and (one / rel).suffix in (".py", ".js", ".json", ".html", ".yaml", ".md", ".css"):
                text = (one / rel).read_text(errors="replace")
                for name in LIVE_NAMES:
                    if name in text:
                        problems.append(f"{rel} names {name}: the live demo's address or setting is in the build (R-PUBLIC-004)")
        # the Vercel project deploys the root with vercel.json: it must leave out what the build leaves out
        try:
            fn = json.loads((root / "vercel.json").read_text())["functions"]["api/index.py"]
            excluded = fn.get("excludeFiles", "")
        except (OSError, KeyError, ValueError):
            excluded = ""
        for word in ("tests", "screenshots", "live*"):
            if word not in excluded:
                problems.append(f"vercel.json does not exclude {word} from the function (R-PUBLIC-004)")
        entry = (root / "api/index.py").read_text() if (root / "api/index.py").exists() else ""
        if 'os.environ["PCM_DEPLOYMENT_MODE"] = "public"' not in entry or "check_start()" not in entry:
            problems.append("api/index.py does not fix the public mode and check the start (R-PUBLIC-004)")
        # the workspace's checks for lab addresses and secrets, run over the build
        tools = args.workspace / "tools"
        if not (tools / "lab_addresses.py").exists() or not (tools / "secret_values.py").exists():
            print(f"NOT RUN: the workspace's lab_addresses.py and secret_values.py are not in {tools}")
            return 2
        subprocess.run(["git", "init", "-q"], cwd=one, check=True)
        subprocess.run(["git", "add", "-A"], cwd=one, check=True)
        names = [n for n in os.environ.get("LAB_PRIVATE_NAMES", "").split(",") if n.strip()]
        problems += load("lab_addresses", tools / "lab_addresses.py").problems_in("public-build", one, names)
        problems += load("secret_values", tools / "secret_values.py").problems_in("public-build", one)
        # the route list of the public build against the lab server's
        lab, public = (None, None) if args.no_probe else (Running(root, "lab"), Running(one, "public"))
        try:
            if args.no_probe:
                PROBES_NOW, LIVE_NOW = [], []
            else:
                PROBES_NOW, LIVE_NOW = PROBES, LIVE_PROBES
            for path in PROBES_NOW:
                (lc, _), (pc, ph) = lab.get(path), public.get(path)
                if lc != pc:
                    problems.append(f"{path}: the lab server answers {lc}, the public build {pc}")
                if "noindex" not in (ph.get("X-Robots-Tag") or ""):
                    problems.append(f"{path}: the public build sends no noindex")
            for path in LIVE_NOW:
                code, ph = public.get(path)
                if code != 404:
                    problems.append(f"{path}: the public build answers {code}, not 404 (R-PUBLIC-004)")
        finally:
            if lab:
                lab.stop()
                public.stop()
    for p in problems:
        print("FAIL", p)
    print(f"Public build: {len(m1)} files, {len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
