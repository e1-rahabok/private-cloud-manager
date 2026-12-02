"""Tests of the health address `/health` (R-WS-028, T-WS-028e): the public demo answers 200 with `ok`, `ask` and `kill`,
reads the switch and the day's spend, and makes no model call.

Run from the repository root:  python3 -m unittest pcm.core.tests.test_health -v
"""
from __future__ import annotations

import os
os.environ["PCM_DB"] = ":memory:"
import json
import unittest

from pcm.core import deployment
from pcm.core.tests.test_public import Running, get


class Health(Running):
    ENV = {"PCM_PUBLIC_QUESTIONS": "open", "PCM_PUBLIC_DAILY_CEILING_USD": "1.65"}

    def read(self):
        code, body, headers = get(self.base + "/health")
        return code, json.loads(body), headers

    def test_WS028e_answers_200_with_ok_and_no_model_call(self):
        code, body, headers = self.read()
        self.assertEqual(code, 200)
        self.assertEqual(body, {"ok": True, "ask": "open", "kill": False})
        self.assertEqual(self.fake.calls, [], "the health address called Agent E2")
        self.assertEqual(headers.get("Cache-Control"), "no-store")

    def test_WS028e_the_ceiling_reached_reads_closed_with_the_spend(self):
        deployment.limits().spend({"prompt_tokens": 1_000_000, "completion_tokens": 400_000})  # US$1.80 at the default prices
        code, body, _ = self.read()
        self.assertEqual(code, 200)
        self.assertEqual((body["ok"], body["ask"], body["kill"], body["spend_usd"]), (True, "closed", False, 1.8))
        self.assertEqual(self.fake.calls, [])

    def test_WS028e_a_switch_set_to_closed_reads_kill(self):
        deployment.limits().env["PCM_PUBLIC_QUESTIONS"] = "closed"
        code, body, _ = self.read()
        self.assertEqual((code, body["ask"], body["kill"]), (200, "closed", True))
        self.assertEqual(self.fake.calls, [])


class NotYetOpened(Running):
    ENV = {"PCM_PUBLIC_QUESTIONS": ""}

    def test_WS028e_a_switch_never_set_is_closed_but_is_not_a_kill(self):
        code, body, _ = get(self.base + "/health")[0], json.loads(get(self.base + "/health")[1]), None
        self.assertEqual((code, body), (200, {"ok": True, "ask": "closed", "kill": False}))


if __name__ == "__main__":
    unittest.main()
