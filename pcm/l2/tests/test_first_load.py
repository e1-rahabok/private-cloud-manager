"""R-PUBLIC-005: the L2 Monitor opens fast on first load. T-PUBLIC-005a to 005d."""
import json
import os
import subprocess
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[3]
BUDGET_SECONDS = 3.0  # first open, fresh process, no clock in the address: tree then Summary (before the change: 7.8 s on the machine that now takes 2.0 s)


class FirstLoad(unittest.TestCase):
    def test_budget_in_a_fresh_process(self):
        """T-PUBLIC-005a"""
        r = subprocess.run([sys.executable, str(ROOT / "tools" / "time_l2_first_load.py")], capture_output=True, text=True, cwd=ROOT,
                           env={**os.environ, "PCM_DB": ":memory:"})
        self.assertEqual(r.returncode, 0, r.stderr)
        total = float(r.stdout.strip().splitlines()[-1].split()[0])
        self.assertLessEqual(total, BUDGET_SECONDS, r.stdout)

    def test_unpinned_clock_is_the_start_of_the_collection_cycle(self):
        """T-PUBLIC-005b: every call in one cycle gets one clock."""
        from pcm.core import generator
        now = generator.parse_now(None)
        self.assertEqual((now.second, now.microsecond, now.minute % 5), (0, 0, 0))
        self.assertLessEqual((datetime.now(timezone.utc) - now).total_seconds(), 5 * 60 + 1)
        self.assertEqual(generator.parse_now("2026-10-19T10:07:31+08:00").minute, 7)  # a pinned clock is used as given

    def test_spec_files_are_looked_at_once_a_second(self):
        """T-PUBLIC-005c"""
        from pcm.core import generator
        generator.load_spec()
        with mock.patch.object(Path, "stat", side_effect=AssertionError("stat called")):
            for _ in range(1000):
                generator.load_spec()

    def test_many_threads_in_a_fresh_process(self):
        """T-PUBLIC-005g: the first calls of a cold server, on 16 threads at once, all get the specification."""
        code = ("import sys, threading; sys.path.insert(0, %r)\n"
                "from pcm.core import generator\n"
                "bad = []\n"
                "def go():\n"
                "    try: generator.load_spec()['estate']\n"
                "    except BaseException as e: bad.append(repr(e))\n"
                "ts = [threading.Thread(target=go) for _ in range(16)]\n"
                "[t.start() for t in ts]; [t.join() for t in ts]\n"
                "print(len(bad), bad[:1])\n") % str(ROOT)
        for _ in range(3):
            r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, cwd=ROOT)
            self.assertTrue(r.stdout.startswith("0 "), r.stdout + r.stderr)

    def test_same_clock_gives_the_same_data_once(self):
        """T-PUBLIC-005d"""
        from pcm.core import generator
        now = datetime(2026, 10, 19, 2, 5, tzinfo=timezone.utc)
        self.assertIs(generator.generate(now), generator.generate(now))
        self.assertIsNot(generator.generate(now), generator.generate(now, enable=("E-7",)))


if __name__ == "__main__":
    unittest.main()
