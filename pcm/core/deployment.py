"""Deployment mode of PCM: the private lab server or the public synthetic demo (R-PUBLIC-004, DESIGN-32).

GENERATED from spec/requirements/public-demo.md. Do not edit by hand (D-070).

PCM_DEPLOYMENT_MODE is read once at start. `lab`, or the setting absent: PCM runs as it does on the lab VM.
`public`: PCM loads the six synthetic roles and Agent E2's panel only. It never loads a live route or a VCF Operations
setting, and it refuses to start when a VCF Operations setting is present. Visitors' questions to Agent E2 pass the limits
of this module before any model call (R-PUBLIC-003).
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import threading
import time
import urllib.request
from datetime import datetime, timezone

MODES = ("lab", "public")
# A setting of the live demo's VCF Operations connection (R-LIVE-007, R-LIVE-008): the public mode holds none.
VCF_OPS_SETTING = re.compile(r"^(PCM_VCFOPS_|PCM_VCF_OPS_|VCFOPS_|VCF_OPS_)", re.I)
# What the public demo answers with while its questions are closed or limited, in plain words.
NOTICES = {
    "closed": "Questions to Agent E2 open soon. Until then, this demo shows the stored explanations.",
    "ceiling": "Agent E2 has answered all it can for today. Questions open again at midnight UTC. The stored explanations are still here.",
    "limit": "You have asked the most questions allowed for now. Try again later. The stored explanations are still here.",
    "refused": "That question cannot be sent. Ask it in at least 3 letters and under 4,000 characters, and not 3 times in a row.",
}
AI_NOTE = "Written by AI from a knowledge base that is still being reviewed."
MAX_QUESTION = 4000
MIN_LETTERS = 3
PER_HOUR = 10
PER_DAY = 30


class StartError(SystemExit):
    """The refusal to start: the exit message names the setting."""


def mode(environ=None) -> str:
    env = os.environ if environ is None else environ
    m = (env.get("PCM_DEPLOYMENT_MODE") or "lab").strip().lower()
    if m not in MODES:
        raise StartError(f"PCM_DEPLOYMENT_MODE must be lab or public, not {m!r}")
    return m


def is_public(environ=None) -> bool:
    return mode(environ) == "public"


def check_start(environ=None) -> str:
    """Returns the mode. In public mode, exits with an error that names the first VCF Operations setting present (R-PUBLIC-004)."""
    env = os.environ if environ is None else environ
    m = mode(env)
    if m == "public":
        found = sorted(k for k in env if VCF_OPS_SETTING.match(k))
        if found:
            raise StartError(f"PCM refuses to start in public mode: the VCF Operations setting {found[0]} is present. "
                             "The public demo reads no lab and no VCF Operations; remove the setting.")
    return m


def is_live_path(path: str) -> bool:
    """The live entry, pages and API (R-LIVE-001): never served in public mode."""
    p = "/" + path.strip("/")
    return p == "/live" or p.startswith("/live/") or p == "/api/live" or p.startswith("/api/live/")


# ---------------------------------------------------------------- limits and counters

class Store:
    """Counters with an expiry: in memory, or in Upstash Redis when its address and token are set (a serverless host keeps no memory)."""

    def __init__(self, environ=None, opener=None):
        env = os.environ if environ is None else environ
        self.url = (env.get("UPSTASH_REDIS_REST_URL") or env.get("KV_REST_API_URL") or "").rstrip("/")
        self.token = env.get("UPSTASH_REDIS_REST_TOKEN") or env.get("KV_REST_API_TOKEN") or ""
        self.opener = opener or urllib.request.urlopen
        self.mem: dict = {}
        self.lock = threading.Lock()

    @property
    def remote(self) -> bool:
        return bool(self.url and self.token)

    def _cmd(self, *args):
        req = urllib.request.Request(self.url, data=json.dumps(list(args)).encode(),
                                     headers={"Authorization": f"Bearer {self.token}", "Content-Type": "application/json"})
        with self.opener(req, timeout=3) as r:
            return json.loads(r.read()).get("result")

    def add(self, key: str, amount: float, ttl: int) -> float:
        """Adds to a counter that expires `ttl` seconds after its first add; returns the new value."""
        if self.remote:
            try:
                v = self._cmd("INCRBYFLOAT", key, amount)
                if float(v) == amount:
                    self._cmd("EXPIRE", key, ttl)
                return float(v)
            except (OSError, ValueError, TypeError):
                pass  # the store cannot be reached: fall back to this instance's memory, never open the gate
        with self.lock:
            now = time.time()
            value, until = self.mem.get(key, (0.0, 0.0))
            if until <= now:
                value, until = 0.0, now + ttl
            self.mem[key] = (value + amount, until)
            return value + amount

    def get(self, key: str) -> float:
        if self.remote:
            try:
                v = self._cmd("GET", key)
                return float(v) if v is not None else 0.0
            except (OSError, ValueError, TypeError):
                pass
        with self.lock:
            value, until = self.mem.get(key, (0.0, 0.0))
            return value if until > time.time() else 0.0

    def text(self, key: str):
        """A text setting kept in the store (the switch), or None."""
        if not self.remote:
            return None
        try:
            return self._cmd("GET", key)
        except (OSError, ValueError, TypeError):
            return None


def _utc(now=None) -> datetime:
    return now or datetime.now(timezone.utc)


class PublicLimits:
    """The checks before any model call of the public demo (R-PUBLIC-003): the switch, the daily ceiling, the per-address
    limit and the free filter on the text. No visitor identifier is stored: an address is kept only as a keyed hash in a
    counter that expires within a day, and a question's text is kept nowhere here."""

    def __init__(self, environ=None, store: Store | None = None, clock=None):
        self.env = os.environ if environ is None else environ
        self.store = store or Store(self.env)
        self.clock = clock or _utc
        self.salt = (self.env.get("PCM_PUBLIC_SALT") or os.urandom(16).hex()).encode()
        self._last = None

    # settings, read at each call so a change of the switch needs no restart
    def questions_open(self) -> bool:
        stored = self.store.text("pcm:public:questions")  # "open" or "closed", set by the author without a redeploy
        value = (stored or self.env.get("PCM_PUBLIC_QUESTIONS") or "closed").strip().lower()
        return value == "open"  # anything else, an empty value too, is closed

    def ceiling_usd(self) -> float:
        return float(self.env.get("PCM_PUBLIC_DAILY_CEILING_USD") or 1.65)  # the limit of isvara.io's Ask (R-PROTECT-005)

    def price_per_m(self) -> tuple[float, float]:
        # Dollars per million tokens, in and out. Set from the gateway's price list; the defaults are high on purpose, so an
        # unset price closes the day early and never late.
        return (float(self.env.get("PCM_PUBLIC_PRICE_IN_PER_M") or 1.0), float(self.env.get("PCM_PUBLIC_PRICE_OUT_PER_M") or 2.0))

    def _day(self) -> str:
        return self.clock().strftime("%Y%m%d")

    def spent_today(self) -> float:
        return self.store.get(f"pcm:public:spend:{self._day()}")

    def _who(self, address: str) -> str:
        return hmac.new(self.salt + self._day().encode(), (address or "?").encode(), hashlib.sha256).hexdigest()[:20]

    @staticmethod
    def filtered(text: str) -> bool:
        t = (text or "").strip()
        return len(re.findall(r"[^\W\d_]", t)) < MIN_LETTERS or len(t) > MAX_QUESTION

    def _repeat(self, who: str, text: str) -> bool:
        key = f"pcm:public:last:{who}"
        h = hashlib.sha256(text.strip().lower().encode()).hexdigest()[:12]
        with self.store.lock:
            seen = self.store.mem.get(key, ("", 0))
            n = seen[1] + 1 if seen[0] == h else 1
            self.store.mem[key] = (h, n)
        return n >= 3

    def check(self, address: str, question: str | None = None) -> str | None:
        """None when the call may go on; else the key of the notice to show. A question counts against the address once."""
        if not self.questions_open():
            return "closed"
        if self.spent_today() >= self.ceiling_usd():
            return "ceiling"
        if question is None:
            return None
        if self.filtered(question):
            return "refused"
        who = self._who(address)
        if self._repeat(who, question):
            return "refused"
        hour = self.store.add(f"pcm:public:h:{who}:{self.clock().strftime('%Y%m%d%H')}", 1, 3600)
        day = self.store.add(f"pcm:public:d:{who}:{self._day()}", 1, 86400)
        if hour > PER_HOUR or day > PER_DAY:
            return "limit"
        return None

    def spend(self, usage: dict | None) -> float:
        """Counts an answer's cost, its tokens times the price, toward today's ceiling."""
        u = usage or {}
        pin, pout = self.price_per_m()
        cost = (u.get("prompt_tokens") or 0) * pin / 1e6 + (u.get("completion_tokens") or 0) * pout / 1e6
        if cost > 0:
            self.store.add(f"pcm:public:spend:{self._day()}", cost, 2 * 86400)
        return cost


    def switch_set(self) -> bool:
        """True when the author has set the questions switch (stored or in the project's settings); an unset switch is closed
        but is not a turned-on kill switch."""
        return bool(self.store.text("pcm:public:questions") or self.env.get("PCM_PUBLIC_QUESTIONS"))


LIMITS: PublicLimits | None = None


def limits() -> PublicLimits:
    global LIMITS
    if LIMITS is None:
        LIMITS = PublicLimits()
    return LIMITS


def notice(key: str) -> dict:
    """The body the panel shows in place of an answer: a plain notice and the stored explanations (R-PUBLIC-003)."""
    return {"type": None, "content": "", "questions": [], "files_read": [], "lead": "", "computed": [], "model": None,
            "knowledge_commit": None, "source": "closed", "reason": key, "notice": NOTICES[key]}


def caller_address(headers, peer: str) -> str:
    """The visitor's address as the platform reports it (Vercel sets these headers; a header the visitor sends itself is replaced)."""
    for name in ("x-vercel-forwarded-for", "x-real-ip"):
        v = headers.get(name)
        if v:
            return v.split(",")[0].strip()
    return peer


def with_ai_note(out: dict) -> dict:
    """Every answer of the public demo carries the note that it is written by AI from a knowledge base still being reviewed."""
    out = dict(out)
    out["ai_note"] = AI_NOTE
    if out.get("source") == "service" and out.get("content"):
        out["content"] = out["content"].rstrip() + "\n\n" + AI_NOTE
    return out


def health(lim: PublicLimits | None = None) -> dict:
    """The answer of `/health` (R-WS-028): `ok`, `ask` (open or closed) and `kill` (true or false). It reads the switch and the
    day's spend, and makes no model call. `kill` is true when the switch is set and is not `open`; a switch never set reads
    `ask: closed` and `kill: false`, because the questions have not been opened yet."""
    lim = lim or limits()
    opened = lim.questions_open()
    kill = lim.switch_set() and not opened
    spent = lim.spent_today()
    ceiling = spent >= lim.ceiling_usd()
    body = {"ok": True, "ask": "open" if opened and not ceiling else "closed", "kill": kill}
    if ceiling:
        body["spend_usd"] = round(spent, 2)
    return body
