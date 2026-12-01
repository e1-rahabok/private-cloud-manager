"""Tests of the public deployment mode (R-PUBLIC-001, R-PUBLIC-003, R-PUBLIC-004).

GENERATED from spec/requirements/public-demo.md. Do not edit by hand (D-070).
Run from the repository root:  python3 -m unittest pcm.core.tests.test_public -v
"""
from __future__ import annotations

import os
os.environ["PCM_DB"] = ":memory:"
import json
import threading
import unittest
import urllib.error
import urllib.request
from datetime import datetime, timezone
from http.server import ThreadingHTTPServer
from unittest import mock

from pcm.core import agent_e2, deployment, server

from urllib.parse import quote
REAL_POST_RAW = agent_e2._post_raw  # before any test replaces it with the fake
NOW = quote("2026-10-19T10:05:00+08:00")
SYNTHETIC_PAGES = list(server.PAGES) + ["/exec", "/l2", "/docs/threshold/th-cluster-perf-red", "/demo/switcher.js"]
SYNTHETIC_API = ["/api/exec/summary", "/api/noc/wall", "/api/l2/tree", "/api/capacity/week", "/api/docs"]


class FakeService:
    """A fake Agent E2: records every call, answers with the usage it was told to."""
    def __init__(self, tokens=(1000, 500)):
        self.calls, self.tokens, self.secret_seen = [], tokens, []

    def __call__(self, url, body, timeout):
        self.calls.append((url, body))
        self.secret_seen.append(os.environ.get("PCM_AGENT_E2_SECRET"))
        if url.endswith("/v1/answer"):
            return {"type": "answer", "content": "Fine.", "lead": "", "questions": [], "files_read": [], "model": "fake",
                    "knowledge_commit": "abc1234", "usage": {"prompt_tokens": self.tokens[0], "completion_tokens": self.tokens[1]}}
        return {"continues": True, "by": "model"}


def get(url, headers=None):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers or {}), timeout=10) as r:  # nosec B310 (test of a local server, an http address built in the test)
            return r.status, r.read(), dict(r.headers)
    except urllib.error.HTTPError as e:
        return e.code, e.read(), dict(e.headers)


def post(url, body, headers=None):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json", **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:  # nosec B310 (test of a local server, an http address built in the test)
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


class Running(unittest.TestCase):
    """PCM started in a mode, on a free port, with a fake Agent E2."""
    MODE = "public"
    ENV: dict = {}

    def setUp(self):
        env = {"PCM_DEPLOYMENT_MODE": self.MODE, "PCM_AGENT_E2_URL": "http://agent.example", **self.ENV}
        patcher = mock.patch.dict(os.environ, env)
        patcher.start()
        self.addCleanup(patcher.stop)
        deployment.LIMITS = None
        self.addCleanup(setattr, deployment, "LIMITS", None)
        self.fake = FakeService()
        p = mock.patch("pcm.core.agent_e2._post_raw", self.fake)
        p.start()
        self.addCleanup(p.stop)
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        self.addCleanup(self.httpd.server_close)
        self.addCleanup(self.httpd.shutdown)
        self.base = f"http://127.0.0.1:{self.httpd.server_address[1]}"

    def ask(self, question="Why is Cluster Performance low?", headers=None, route="l2"):
        return post(f"{self.base}/api/{route}/agent/ask?now={NOW}", {"question": question, "context": {"kind": "page"}}, headers)


class PublicMode(Running):
    ENV = {"PCM_PUBLIC_QUESTIONS": "open"}

    def test_PCMSEC001_a_cross_site_write_is_refused_and_leaves_no_record(self):  # T-PCMSEC-001a
        from pcm.core import store
        url = f"{self.base}/api/noc/_reset"
        before = len(store.records())
        host = self.base.split("//")[1]
        bad = ({"Content-Type": "text/plain"}, {"Content-Type": "application/x-www-form-urlencoded"}, {"Content-Type": ""},
               {"Content-Type": "application/json", "Origin": "http://evil.example"},
               {"Content-Type": "application/json", "Origin": "null"},
               {"Content-Type": "application/json", "Host": "rebind.evil.example"})
        for headers in bad:
            req = urllib.request.Request(url, data=b"{}", headers=headers)
            with self.assertRaises(urllib.error.HTTPError) as e:
                urllib.request.urlopen(req, timeout=10)  # nosec B310 (test of a local server, an http address built in the test)
            self.assertEqual(e.exception.code, 403, headers)
        self.assertEqual(len(store.records()), before)
        code, _ = post(url, {}, {"Origin": "http://" + host})  # the page's own origin still writes
        self.assertEqual(code, 200)

    def test_PCMSEC001_a_refused_case_write_changes_nothing(self):  # T-PCMSEC-001a
        from pcm.core import store
        n = len(store.records())
        req = urllib.request.Request(f"{self.base}/api/noc/ack?now={NOW}", data=b'{"actor_human":"mallory"}', headers={"Content-Type": "text/plain"})
        with self.assertRaises(urllib.error.HTTPError) as e:
            urllib.request.urlopen(req, timeout=10)  # nosec B310 (test of a local server, an http address built in the test)
        self.assertEqual(e.exception.code, 403)
        self.assertEqual(len(store.records()), n)

    def test_PCMSEC001_the_host_list(self):  # T-PCMSEC-001a
        env = {"PCM_ALLOWED_HOSTS": "pcm.lab.example, localhost"}
        ok = {"Content-Type": "application/json", "Host": "pcm.lab.example:8080"}
        self.assertIsNone(server.write_refusal(ok, False, env))
        self.assertEqual(server.write_refusal({**ok, "Host": "10.20.0.5:8080"}, False, env)[0], 403)  # a list is the whole list
        self.assertEqual(server.write_refusal({**ok, "Origin": "https://other.example"}, False, env)[0], 403)
        self.assertIsNone(server.write_refusal({**ok, "Origin": "http://pcm.lab.example:8080"}, False, env))
        self.assertIsNone(server.write_refusal({"Content-Type": "application/json; charset=utf-8", "Host": "10.20.0.5:8080"}, False, {}))
        self.assertEqual(server.write_refusal({"Content-Type": "application/json", "Host": "evil.example"}, False, {})[0], 403)

    def test_PCMSEC002_the_record_keeps_the_claimed_name_and_the_client_address(self):  # T-PCMSEC-002a
        from pcm.core import store
        code, _ = post(f"{self.base}/api/noc/_reset?now={NOW}", {})
        self.assertEqual(code, 200)
        from pcm.noc import noc
        store.set_client("192.0.2.7")
        rec = noc.record("ack", "inc-x", "alice", "test", None, None, datetime(2026, 10, 19, tzinfo=timezone.utc))
        self.assertEqual((rec["actor_human"], rec["client_address"]), ("alice", "192.0.2.7"))
        stored = store.records()[0]
        self.assertEqual((stored["actor_human"], stored["client_address"]), ("alice", "192.0.2.7"))

    def test_PCMSEC002_an_older_database_gets_the_column_and_its_records_still_read(self):  # T-PCMSEC-002a
        import sqlite3
        from pcm.core import store
        c = sqlite3.connect(":memory:")
        c.execute("CREATE TABLE action_record (seq INTEGER PRIMARY KEY, at TEXT, action TEXT, target TEXT, incident TEXT, actor_agent TEXT, actor_human TEXT, reason TEXT, before TEXT, after TEXT, expires_at TEXT)")
        c.execute("INSERT INTO action_record (at, action, target, actor_human) VALUES ('t', 'a', 'x', 'old')")
        store._ensure_columns(c)
        self.assertIsNone(c.execute("SELECT client_address FROM action_record").fetchone()[0])

    def test_PUBLIC_001a_every_synthetic_page_opens_and_no_live_route_answers(self):  # T-PUBLIC-001a
        for path in SYNTHETIC_PAGES:
            code, body, headers = get(self.base + path + "?now=" + NOW)
            self.assertEqual(code, 200, path)
            self.assertEqual(headers.get("X-Robots-Tag"), "noindex, nofollow", path)
        for path in SYNTHETIC_API:
            self.assertEqual(get(self.base + path + "?now=" + NOW)[0], 200, path)
        for path in ("/live/l2", "/live", "/live/l2/monitor", "/api/live/l2/", "/api/live/l2/tree"):
            code, _, headers = get(self.base + path)
            self.assertEqual(code, 404, path)
            self.assertEqual(headers.get("X-Robots-Tag"), "noindex, nofollow")
        self.assertEqual(post(self.base + "/api/live/l2/agent/ask", {"question": "x"})[0], 404)
        code, body, _ = get(self.base + "/robots.txt")
        self.assertEqual((code, body), (200, b"User-agent: *\nDisallow: /\n"))

    def test_PUBLIC_001a_the_dropdown_has_six_roles_and_no_live_entry(self):  # T-PUBLIC-001a
        js = get(self.base + "/demo/switcher.js")[1].decode()
        names = [l.split("name: '")[1].split("'")[0] for l in js.splitlines() if "{ name: '" in l]
        self.assertEqual(len(names), 6)
        self.assertFalse([n for n in names if "live" in n.lower()])
        self.assertNotIn("/live", js)

    def test_PUBLIC_001a_an_answer_carries_the_ai_note(self):  # T-PUBLIC-001a
        code, out = self.ask()
        self.assertEqual(code, 200)
        self.assertEqual(out["source"], "service")
        self.assertIn(deployment.AI_NOTE, out["content"])
        self.assertEqual(out["ai_note"], deployment.AI_NOTE)

    def test_PUBLIC_003a_a_question_is_answered_with_the_demos_own_secret_and_synthetic_data_only(self):  # T-PUBLIC-003a
        with mock.patch.dict(os.environ, {"PCM_AGENT_E2_SECRET": "demo-secret"}):
            self.assertEqual(self.ask()[0], 200)
            self.assertEqual(self.ask(route="noc")[0], 200)
        self.assertEqual(self.fake.secret_seen, ["demo-secret", "demo-secret"])
        sent = json.dumps([b for _, b in self.fake.calls])
        self.assertNotIn("vcfops", sent.lower())
        self.assertNotIn("live", json.dumps([b.get("facts") for _, b in self.fake.calls]).lower().replace("alive", ""))

    def test_PUBLIC_003a_pcm_sends_the_secret_as_a_bearer_header(self):  # T-PUBLIC-003a
        seen = {}

        class Resp:
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self): return b"{}"

        def opener(req, timeout):
            seen.update(req.headers)
            return Resp()
        with mock.patch.dict(os.environ, {"PCM_AGENT_E2_SECRET": "demo-secret"}), mock.patch("urllib.request.urlopen", opener):
            REAL_POST_RAW("http://agent.example/v1/answer", {"question": "q"}, 5)
        self.assertEqual(seen.get("Authorization"), "Bearer demo-secret")
        seen.clear()
        with mock.patch.dict(os.environ), mock.patch("urllib.request.urlopen", opener):
            os.environ.pop("PCM_AGENT_E2_SECRET", None)
            REAL_POST_RAW("http://agent.example/v1/answer", {"question": "q"}, 5)
        self.assertNotIn("Authorization", seen)

    def test_PUBLIC_003b_the_limit_per_address(self):  # T-PUBLIC-003b
        a, b = {"x-vercel-forwarded-for": "198.51.100.7"}, {"x-vercel-forwarded-for": "198.51.100.8"}
        for i in range(deployment.PER_HOUR):
            self.assertEqual(self.ask(f"Why is question number {i} slow?", a)[1]["source"], "service", i)
        calls = len(self.fake.calls)
        out = self.ask("One question too many, please", a)[1]
        self.assertEqual((out["source"], out["reason"]), ("closed", "limit"))
        self.assertEqual(len(self.fake.calls), calls)  # no model call
        self.assertEqual(self.ask("Another address asks this", b)[1]["source"], "service")

    def test_PUBLIC_003b_the_free_filter(self):  # T-PUBLIC-003b
        calls = len(self.fake.calls)
        for text in ("  ", "??", "ab", "x" * 4001):
            code, out = self.ask(text)
            self.assertEqual((code, out.get("reason")), (200, "refused"), text[:5])
        for _ in range(3):
            out = self.ask("The very same question")[1]
        self.assertEqual(out["reason"], "refused")  # the third time in a row
        self.assertEqual(len(self.fake.calls), calls + 2)

    def test_PUBLIC_003b_the_daily_ceiling(self):  # T-PUBLIC-003b
        # US$1 a million tokens in and out; 1.65 million tokens close the day (the check of isvara.io's R-PROTECT-005a)
        self.fake.tokens = (1_000_000, 0)
        with mock.patch.dict(os.environ, {"PCM_PUBLIC_PRICE_IN_PER_M": "1", "PCM_PUBLIC_PRICE_OUT_PER_M": "1"}):
            self.assertEqual(self.ask("First question of the day")[1]["source"], "service")  # 1.00
            self.fake.tokens = (650_000, 0)
            self.assertEqual(self.ask("Second question of the day")[1]["source"], "service")  # 1.65 reached
            calls = len(self.fake.calls)
            out = self.ask("Third question of the day")[1]
            self.assertEqual((out["source"], out["reason"]), ("closed", "ceiling"))
            self.assertEqual(len(self.fake.calls), calls)
            self.assertEqual(self.ask("A question of the NOC", route="noc")[1]["reason"], "ceiling")
            # the next day it opens again
            tomorrow = datetime(2099, 1, 1, tzinfo=timezone.utc)
            deployment.limits().clock = lambda: tomorrow
            self.assertEqual(self.ask("A question on the next day")[1]["source"], "service")


class ClosedSwitch(Running):
    ENV: dict = {}  # no setting: a fresh deployment

    def test_PUBLIC_003b_a_fresh_deployment_starts_closed(self):  # T-PUBLIC-003b
        out = self.ask()[1]
        self.assertEqual((out["source"], out["reason"]), ("closed", "closed"))
        self.assertEqual(out["notice"], deployment.NOTICES["closed"])
        self.assertEqual(self.fake.calls, [])
        topic = post(f"{self.base}/api/l2/agent/topic", {"question": "Why?", "history": [{"question": "a", "answer": "b"}]})[1]
        self.assertEqual((topic["continues"], topic["source"]), (None, "closed"))
        self.assertEqual(self.fake.calls, [])

    def test_PUBLIC_003b_the_panel_check_says_closed_and_asks_no_service(self):  # T-PUBLIC-003b
        for route in ("l2", "noc"):
            h = get(f"{self.base}/api/{route}/agent/health")
            self.assertEqual(h[0], 200)
            out = json.loads(h[1])
            self.assertEqual((out["available"], out["closed"], out["notice"]), (False, True, deployment.NOTICES["closed"]), route)
        self.assertEqual(self.fake.calls, [])

    def test_PUBLIC_003b_the_rest_of_the_demo_stays_open_while_questions_are_closed(self):  # T-PUBLIC-003b
        self.assertEqual(get(self.base + "/exec?now=" + NOW)[0], 200)
        self.assertEqual(get(self.base + "/api/noc/wall?now=" + NOW)[0], 200)

    def test_PUBLIC_003b_the_switch_closes_at_once_and_an_empty_value_is_closed(self):  # T-PUBLIC-003b
        for value, expect in (("open", "service"), ("closed", "closed"), ("", "closed"), ("yes", "closed"), ("OPEN", "service")):
            with mock.patch.dict(os.environ, {"PCM_PUBLIC_QUESTIONS": value}):
                self.assertEqual(self.ask(f"Why is this {value or 'blank'} question slow?")[1]["source"], expect, value)

    def test_PUBLIC_003b_the_stored_switch_wins_over_the_setting(self):  # T-PUBLIC-003b
        # With Upstash set, the author flips "pcm:public:questions" and the next question obeys, with no redeploy.
        values = {"pcm:public:questions": "open"}

        class Resp:
            def __init__(self, v): self.v = v
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self): return json.dumps({"result": self.v}).encode()

        def opener(req, timeout):
            cmd = json.loads(req.data)
            return Resp(values.get(cmd[1]) if cmd[0] == "GET" else 1)
        store = deployment.Store({"UPSTASH_REDIS_REST_URL": "https://store.example", "UPSTASH_REDIS_REST_TOKEN": "t"}, opener)
        limits = deployment.PublicLimits({"PCM_PUBLIC_QUESTIONS": "closed"}, store)
        self.assertTrue(limits.questions_open())
        values["pcm:public:questions"] = "closed"
        self.assertFalse(limits.questions_open())


class Starting(unittest.TestCase):
    def test_PUBLIC_004b_a_vcf_operations_setting_stops_the_start_and_is_named(self):  # T-PUBLIC-004b
        for name in ("PCM_VCFOPS_URL", "PCM_VCFOPS_PASSWORD", "PCM_VCFOPS_CA_FILE", "PCM_VCFOPS_USER"):
            with self.assertRaises(SystemExit) as e:
                deployment.check_start({"PCM_DEPLOYMENT_MODE": "public", name: "x"})
            self.assertIn(name, str(e.exception))
        for env in ({"PCM_DEPLOYMENT_MODE": "public"}, {"PCM_DEPLOYMENT_MODE": "public", "AI_GATEWAY_API_KEY": ""}):
            self.assertEqual(deployment.check_start(env), "public")

    def test_PUBLIC_004b_the_lab_keeps_its_setting(self):  # T-PUBLIC-004b
        for env in ({}, {"PCM_DEPLOYMENT_MODE": "lab", "PCM_VCFOPS_URL": "https://ops.example"}):
            self.assertEqual(deployment.check_start(env), "lab")

    def test_an_unknown_mode_stops_the_start(self):
        with self.assertRaises(SystemExit):
            deployment.check_start({"PCM_DEPLOYMENT_MODE": "demo"})

    def test_main_checks_before_it_serves(self):  # T-PUBLIC-004b
        with mock.patch.dict(os.environ, {"PCM_DEPLOYMENT_MODE": "public", "PCM_VCFOPS_URL": "https://ops.example"}), \
                mock.patch("sys.argv", ["server"]), mock.patch.object(server, "ThreadingHTTPServer") as served:
            with self.assertRaises(SystemExit) as e:
                server.main()
            self.assertIn("PCM_VCFOPS_URL", str(e.exception))
            served.assert_not_called()


class LabModeUnchanged(Running):
    MODE = "lab"

    def test_PUBLIC_004a_lab_mode_answers_every_route_it_answered_before(self):  # T-PUBLIC-004a
        for path in SYNTHETIC_PAGES + SYNTHETIC_API:
            code, _, headers = get(self.base + path + "?now=" + NOW)
            self.assertEqual(code, 200, path)
            self.assertNotIn("X-Robots-Tag", headers)  # the lab sends nothing new
        self.assertEqual(get(self.base + "/robots.txt")[0], 404)

    def test_PUBLIC_004a_lab_mode_asks_with_no_limit_note_or_gate(self):  # T-PUBLIC-004a
        out = self.ask()[1]
        self.assertEqual(out["source"], "service")
        self.assertNotIn("ai_note", out)
        self.assertNotIn(deployment.AI_NOTE, out["content"])
        self.assertEqual(self.fake.secret_seen, [None])

    def test_the_default_mode_is_lab(self):
        self.assertEqual(deployment.mode({}), "lab")
        self.assertFalse(deployment.is_public({}))


class DraftsInPublicMode(unittest.TestCase):
    def test_a_draft_makes_no_model_call_in_public_mode(self):  # R-PUBLIC-003: no key reaches PCM
        settings = {"agent_e2.model": "m", "agent_e2.mode": "live", "agent_e2.api_key_env": "AI_GATEWAY_API_KEY",
                    "agent_e2.endpoint": "https://gateway.example/v1"}
        with mock.patch.dict(os.environ, {"PCM_DEPLOYMENT_MODE": "public", "AI_GATEWAY_API_KEY": "present"}), \
                mock.patch.object(agent_e2, "_post") as post_:
            out = agent_e2.draft_facts({}, "explain", settings, [], "Template: text")
        post_.assert_not_called()
        self.assertEqual(out["text"], "Template: text")


if __name__ == "__main__":
    unittest.main()
