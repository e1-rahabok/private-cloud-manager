"""Tests of R-PCMSEC-003: the server limits what it reads and sends security headers (T-PCMSEC-003a to c).

GENERATED from spec/requirements/security.md. Do not edit by hand (D-070).
Run from the repository root:  python3 -m unittest pcm.core.tests.test_server_limits -v
"""
from __future__ import annotations

import os
import socket
import threading
import time
import unittest
from http.server import ThreadingHTTPServer
from unittest import mock

from pcm.core import deployment, server

CSP = ("default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
       "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")


def raw(port, request: bytes, timeout=5):
    """Send raw bytes, return (status, headers dict lower-cased, body)."""
    with socket.create_connection(("127.0.0.1", port), timeout=timeout) as s:
        s.sendall(request)
        data = b""
        while True:
            try:
                chunk = s.recv(65536)
            except socket.timeout:
                break
            if not chunk:
                break
            data += chunk
    head, _, body = data.partition(b"\r\n\r\n")
    lines = head.decode("latin-1").split("\r\n")
    headers = {k.lower(): v.strip() for k, _, v in (l.partition(":") for l in lines[1:])}
    return int(lines[0].split()[1]), headers, body


def post_request(length: str, extra: str = "", host="127.0.0.1") -> bytes:
    return (f"POST /api/noc/_reset HTTP/1.0\r\nHost: {host}\r\nContent-Type: application/json\r\n{extra}"
            f"Content-Length: {length}\r\n\r\n").encode()


class Limits(unittest.TestCase):
    ENV = {"PCM_DEPLOYMENT_MODE": "lab", "PCM_DB": ":memory:"}

    def setUp(self):
        p = mock.patch.dict(os.environ, {**self.ENV, **getattr(self, "EXTRA_ENV", {})})
        p.start()
        self.addCleanup(p.stop)
        deployment.LIMITS = None
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        self.addCleanup(self.httpd.server_close)
        self.addCleanup(self.httpd.shutdown)
        self.port = self.httpd.server_address[1]

    def next_request_answers(self):
        status, _, _ = raw(self.port, b"GET /api/exec/summary HTTP/1.0\r\nHost: 127.0.0.1\r\n\r\n")
        self.assertEqual(status, 200)


class ContentLength(Limits):
    def test_T_PCMSEC_003a_bad_and_huge_lengths(self):
        for value, want in (("99999999", 413), ("1048577", 413), ("-5", 400), ("1_0", 400), ("+5", 400), ("abc", 400), ("١٢", 400)):
            with self.subTest(length=value):
                status, headers, _ = raw(self.port, post_request(value))
                self.assertEqual(status, want)
                self.next_request_answers()

    def test_a_valid_length_is_read(self):
        body = b"{}"
        status, _, _ = raw(self.port, post_request(str(len(body))) + body)
        self.assertEqual(status, 200)

    def test_no_body_is_read_for_a_refused_length(self):
        # Send a header that says 99999999 and then only 10 bytes: the answer must come without waiting for the rest.
        started = time.time()
        status, _, _ = raw(self.port, post_request("99999999") + b"0123456789", timeout=3)
        self.assertEqual(status, 413)
        self.assertLess(time.time() - started, 2)


class Timeout(Limits):
    EXTRA_ENV = {"PCM_READ_TIMEOUT_SECONDS": "1"}

    def test_T_PCMSEC_003a_silent_connection_is_closed(self):
        started = time.time()
        with socket.create_connection(("127.0.0.1", self.port), timeout=5) as s:
            self.assertEqual(s.recv(1024), b"")  # the server closed it
        self.assertLess(time.time() - started, 3)
        self.next_request_answers()

    def test_default_is_30_seconds(self):
        self.assertEqual(server.read_timeout({}), 30.0)
        self.assertEqual(server.read_timeout({"PCM_READ_TIMEOUT_SECONDS": "1"}), 1.0)


class Refusal(Limits):
    def test_T_PCMSEC_003b_origin_is_refused_before_length(self):
        status, _, _ = raw(self.port, post_request("-5", "Origin: https://example.org\r\n"))
        self.assertEqual(status, 403)


class Headers(Limits):
    def test_T_PCMSEC_003c_page_api_and_errors_carry_both(self):
        for req in (b"GET /exec HTTP/1.0\r\nHost: 127.0.0.1\r\n\r\n", b"GET /api/exec/summary HTTP/1.0\r\nHost: 127.0.0.1\r\n\r\n",
                    b"GET /nope HTTP/1.0\r\nHost: 127.0.0.1\r\n\r\n", post_request("-5"), post_request("99999999"),
                    post_request("2", "Origin: https://example.org\r\n") + b"{}"):
            with self.subTest(req=req[:30]):
                _, headers, _ = raw(self.port, req)
                self.assertEqual(headers.get("x-content-type-options"), "nosniff")
                self.assertEqual(headers.get("content-security-policy"), CSP)


if __name__ == "__main__":
    unittest.main()
