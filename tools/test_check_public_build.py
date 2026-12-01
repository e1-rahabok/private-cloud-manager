"""Planted breaks for tools/check_public_build.py (R-PUBLIC-001 T-PUBLIC-001b, R-PUBLIC-002 T-PUBLIC-002a, R-PUBLIC-004).

GENERATED from spec/requirements/public-demo.md. Do not edit by hand (D-070).
Run from the repository root:  python3 -m unittest tools.test_check_public_build -v

Each test copies PCM to a temporary folder, plants one break and expects the check to fail and to name it. The workspace's
checks for lab addresses and secrets are read from WORKSPACE_DIR or from the clone beside this one; without them the check
exits 2 and these tests report "not run".
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = Path(os.environ.get("WORKSPACE_DIR") or ROOT.parent / "private-cloud-workspace")
# The planted values are put together here, so this file holds no address and no secret for the checks to find.
PRIVATE_ADDRESS = ".".join(["192", "168", "7", "20"])
SECRET_NAME = "api" + "_key"
SECRET_VALUE = "abcdef" + "123456" + "abcdef"
IGNORE = shutil.ignore_patterns("screenshots", "__pycache__", "tests", ".git", "build", "var")


@unittest.skipUnless((WORKSPACE / "tools/lab_addresses.py").exists(), "NOT RUN: the workspace's tools are not beside this clone")
class PlantedBreaks(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / "pcm-copy"
        (self.root / "tools").mkdir(parents=True)
        shutil.copytree(ROOT / "pcm", self.root / "pcm", ignore=IGNORE)
        shutil.copytree(ROOT / "deploy", self.root / "deploy", ignore=IGNORE)
        shutil.copy(ROOT / "tools/build_public.py", self.root / "tools")
        for name in ("api", "vercel.json", "requirements.txt"):
            (shutil.copytree if (ROOT / name).is_dir() else shutil.copy)(ROOT / name, self.root / name)

    def check(self, probe=False):
        cmd = [sys.executable, str(ROOT / "tools/check_public_build.py"), "--root", str(self.root), "--workspace", str(WORKSPACE)]
        if not probe:
            cmd.append("--no-probe")
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        return r.returncode, r.stdout

    def plant(self, rel, text):
        f = self.root / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text)

    def test_a_clean_copy_passes(self):
        code, out = self.check()
        self.assertEqual(code, 0, out)

    def test_a_lab_address_fails(self):  # T-PUBLIC-001b
        self.plant("pcm/core/pages/demo/note.txt", f"the lab is at {PRIVATE_ADDRESS}\n")
        code, out = self.check()
        self.assertEqual(code, 1)
        self.assertIn("note.txt", out)
        self.assertNotIn(PRIVATE_ADDRESS, out)  # the value is never printed

    def test_a_secret_fails(self):  # T-PUBLIC-001b
        self.plant("pcm/core/pages/demo/note.txt", f"const {SECRET_NAME} = '{SECRET_VALUE}';\n")
        code, out = self.check()
        self.assertEqual(code, 1)
        self.assertIn("note.txt", out)
        self.assertNotIn(SECRET_VALUE, out)

    def test_a_live_file_stays_out_of_the_build(self):  # R-PUBLIC-004
        self.plant("pcm/l2/live_reader.py", "X = 1\n")
        self.plant("pcm/l2/pages/live/page.html", "<p>live</p>")
        code, out = self.check()
        self.assertEqual(code, 0, out)  # left out by the build, so nothing live reaches it
        shutil.rmtree(self.root / "build", ignore_errors=True)

    def test_the_live_api_address_in_a_built_file_fails(self):  # R-PUBLIC-004
        self.plant("pcm/l2/pages/l2extra.js", "fetch('/api/live/l2/tree')\n")
        code, out = self.check()
        self.assertEqual(code, 1)
        self.assertIn("/api/live", out)

    def test_a_vcf_operations_setting_in_a_built_file_fails(self):  # R-PUBLIC-004
        self.plant("pcm/core/reader.py", "import os\nURL = os.environ['PCM_VCFOPS_URL']\n")
        code, out = self.check()
        self.assertEqual(code, 1)
        self.assertIn("PCM_VCFOPS_", out)

    def test_a_vercel_function_that_keeps_live_files_fails(self):  # R-PUBLIC-004
        f = self.root / "vercel.json"
        f.write_text(f.read_text().replace(",live*", ""))
        code, out = self.check()
        self.assertEqual(code, 1)
        self.assertIn("live*", out)

    def test_an_entry_that_does_not_fix_the_mode_fails(self):  # R-PUBLIC-004
        f = self.root / "api/index.py"
        f.write_text(f.read_text().replace('os.environ["PCM_DEPLOYMENT_MODE"] = "public"', 'os.environ.setdefault("PCM_DEPLOYMENT_MODE", "public")'))
        code, out = self.check()
        self.assertEqual(code, 1)
        self.assertIn("api/index.py", out)

    def test_a_page_missing_from_the_build_fails(self):  # T-PUBLIC-002a
        sys.path.insert(0, str(ROOT / "tools"))
        import build_public
        original = build_public.sources

        def without_a_page(root=ROOT):
            return [(r, s) for r, s in original(root) if not r.endswith("executive/pages/index.html")]
        build_public.sources = without_a_page
        try:
            sys.argv = ["check", "--root", str(self.root), "--workspace", str(WORKSPACE), "--no-probe"]
            import check_public_build
            check_public_build.build_public.sources = without_a_page
            import io
            from contextlib import redirect_stdout
            buf = io.StringIO()
            with redirect_stdout(buf):
                code = check_public_build.main()
        finally:
            build_public.sources = original
        self.assertEqual(code, 1)
        self.assertIn("executive/pages/index.html", buf.getvalue())

    def test_two_builds_of_one_commit_are_the_same(self):  # T-PUBLIC-002a
        sys.path.insert(0, str(ROOT / "tools"))
        import build_public
        a, b = Path(self.tmp.name) / "a", Path(self.tmp.name) / "b"
        ma, mb = build_public.build(a, self.root), build_public.build(b, self.root)
        self.assertEqual(ma, mb)
        self.assertEqual((a / "MANIFEST.json").read_bytes(), (b / "MANIFEST.json").read_bytes())
        self.assertIn("api/index.py", ma)
        self.assertIn("vercel.json", ma)
        self.assertFalse([k for k in ma if "screenshots" in k or "/tests/" in k])


@unittest.skipUnless((WORKSPACE / "tools/lab_addresses.py").exists(), "NOT RUN: the workspace's tools are not beside this clone")
class RunningBuild(unittest.TestCase):
    def test_the_real_build_starts_in_public_mode_and_answers_like_the_lab(self):  # T-PUBLIC-001a, R-PUBLIC-004
        r = subprocess.run([sys.executable, str(ROOT / "tools/check_public_build.py"), "--workspace", str(WORKSPACE)],
                           capture_output=True, text=True, timeout=600)
        self.assertEqual(r.returncode, 0, r.stdout)


if __name__ == "__main__":
    unittest.main()


class EntryAddressTest(unittest.TestCase):
    """Vercel rewrites every address to /api/index?__p=<address>; the entry must restore the visitor's address."""

    def test_rewrite_keeps_the_address(self):
        import json
        import socket
        import subprocess
        import sys
        import time
        import urllib.error
        import urllib.request

        root = Path(__file__).resolve().parents[1]
        rewrite = json.loads((root / "vercel.json").read_text())["rewrites"][0]
        self.assertEqual(rewrite["destination"], "/api/index?__p=$1")
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        code = (
            "import sys, importlib.util\n"
            f"sys.path.insert(0, {str(root)!r})\n"
            f"sp = importlib.util.spec_from_file_location('idx', {str(root / 'api' / 'index.py')!r})\n"
            "m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)\n"
            "from http.server import ThreadingHTTPServer\n"
            f"ThreadingHTTPServer(('127.0.0.1', {port}), m.handler).serve_forever()\n"
        )
        proc = subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.addCleanup(proc.kill)

        def get(path):
            for _ in range(60):
                try:
                    r = urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=20)  # nosec B310 (test of a local server, an http address built in the test)
                    return r.status, r.read()
                except urllib.error.HTTPError as e:
                    return e.code, e.read()
                except OSError:
                    time.sleep(0.5)
            self.fail("the entry did not start")

        self.assertEqual(get("/api/index?__p=")[0], 200)  # the home page: the address /
        self.assertEqual(get("/api/index?__p=exec")[0], 200)
        self.assertEqual(get("/api/index?__p=live")[0], 404)
        self.assertEqual(get("/api/index?__p=api/live")[0], 404)
