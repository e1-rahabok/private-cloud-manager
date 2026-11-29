"""Vercel entry of the public PCM demo (R-PUBLIC-001, R-PUBLIC-004, DESIGN-32).

The Vercel project builds from the repository root and tools/build_public.py copies this file into the checked build. The mode and the database are fixed here, before PCM loads, so the built
files can only run as the public demo: a setting of the project cannot turn the live parts on.
"""
import os
import sys
from pathlib import Path

os.environ["PCM_DEPLOYMENT_MODE"] = "public"
os.environ["PCM_DB"] = ":memory:"  # nothing a visitor does is kept
os.environ.setdefault("PCM_DEMO_SWITCHER", "1")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pcm.core import deployment  # noqa: E402

deployment.check_start()  # refuses a VCF Operations setting in the project's environment

from http.server import BaseHTTPRequestHandler  # noqa: E402
from urllib.parse import parse_qsl, urlencode, urlsplit  # noqa: E402
from pcm.core.server import Handler  # noqa: E402


class handler(Handler, BaseHTTPRequestHandler):  # Vercel serves the class named handler
    def parse_request(self):
        """Vercel's rewrite sends every address here as /api/index?__p=<address>: restore the visitor's address."""
        ok = super().parse_request()
        if ok:
            u = urlsplit(self.path)
            if u.path == "/api/index":
                q = parse_qsl(u.query, keep_blank_values=True)
                real = next((v for k, v in q if k == "__p"), "")
                rest = urlencode([(k, v) for k, v in q if k != "__p"])
                self.path = "/" + real.lstrip("/") + ("?" + rest if rest else "")
        return ok
