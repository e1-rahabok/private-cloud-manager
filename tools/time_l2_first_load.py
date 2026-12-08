"""Time the L2 Monitor's first open in a fresh process: the calls the page makes with no clock in the address, none cached.

    python3 tools/time_l2_first_load.py            # prints seconds for each call and the total
    python3 tools/time_l2_first_load.py --repeat 3 # the median of three fresh processes

R-PUBLIC-005, T-PUBLIC-005a. The page's first calls are the inventory tree, then the estate's Summary tab."""
from __future__ import annotations

import json
import statistics
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CALLS = ("api/l2/tree?window=24h", "api/l2/monitor/compute/estate/summary?window=24h")

CHILD = """
import json, sys, time
from urllib.parse import urlsplit, parse_qs
sys.path.insert(0, %r)
from pcm.core import server
out = []
for url in %r:
    u = urlsplit("/" + url)
    t = time.perf_counter()
    r = server.route(u.path, parse_qs(u.query))
    out.append(round(time.perf_counter() - t, 3))
    assert r is not None, url
print(json.dumps(out))
"""


def one_run() -> list:
    r = subprocess.run([sys.executable, "-c", CHILD % (str(ROOT), CALLS)], capture_output=True, text=True, check=True, cwd=ROOT)
    return json.loads(r.stdout.strip().splitlines()[-1])


def main(argv: list) -> int:
    n = int(argv[argv.index("--repeat") + 1]) if "--repeat" in argv else 1
    runs = [one_run() for _ in range(n)]
    totals = [sum(r) for r in runs]
    best = runs[totals.index(statistics.median(totals))]
    for url, s in zip(CALLS, best):
        print(f"{s:6.3f} s  {url}")
    print(f"{sum(best):6.3f} s  total (median of {n} fresh processes)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
