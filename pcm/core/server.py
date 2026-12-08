"""Mock PCM API and static page server for the prototype.

GENERATED. Do not edit by hand (D-070).

Run from the repository root:
    python3 -m pcm.core.server --port 8080
Then open http://localhost:8080/exec

Synthetic-only query parameters (pcm/executive/spec/api.yaml): now=<ISO time>, enable=<PCM scenario story IDs, comma-separated>.
"""
from __future__ import annotations

import argparse
import ipaddress
import json
import mimetypes
import os
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from . import deployment, generator, store
from ..capacity import capacity
from ..docs_workspace import docs_workspace
from ..executive import api
from ..l2 import l2, agent_e2_panel as l2_agent_e2_panel, cases as l2_cases, inventory_tree as l2_inventory_tree, improve as l2_improve, monitor as l2_monitor
from ..noc import noc, agent_e2_panel as noc_agent_e2_panel

PCM = Path(__file__).resolve().parents[1]
# The first part of a page address names the folder that serves it: each workspace's pages, and the shared ones in core.
PAGE_FOLDERS = {"exec": PCM / "executive/pages", "noc": PCM / "noc/pages", "l2": PCM / "l2/pages", "capacity": PCM / "capacity/pages",
                "docs": PCM / "docs_workspace/pages", "agent-e2": PCM / "core/pages/agent-e2", "fonts": PCM / "core/pages/fonts",
                "demo": PCM / "core/pages/demo"}


def page_file(path: str) -> Path | None:
    """The file behind a page address, or None. Only files inside the folder of the address's first part are served."""
    first, _, rest = path.lstrip("/").partition("/")
    base = PAGE_FOLDERS.get(first)
    if base is None or not rest:
        return None
    f = (base / rest).resolve()
    return f if base.resolve() in f.parents and f.is_file() else None


def route(path: str, query: dict):
    now = generator.parse_now(query.get("now", [None])[0])
    enable = tuple(s for s in query.get("enable", [""])[0].split(",") if s)
    parts = [p for p in path.split("/") if p]
    if parts[:2] == ["api", "noc"]:
        return noc_get(parts[2:], now, enable)
    if parts[:2] == ["api", "l2"]:
        return l2_get(parts[2:], now, enable, query)
    if parts[:2] == ["api", "docs"]:
        rest = parts[2:]
        if not rest:
            return docs_workspace.index(enable)
        if len(rest) == 2 and rest[0] in docs_workspace.KINDS:
            return docs_workspace.detail(rest[0], rest[1], enable)
        return None
    if parts[:2] == ["api", "capacity"]:
        return capacity_get(parts[2:], now, enable, query)
    if parts[:2] != ["api", "exec"]:
        return None
    ds = generator.generate(now, enable=enable)  # only the Executive page reads it (R-PUBLIC-005)
    rest = parts[2:]
    if rest == ["summary"]:
        return api.summary(ds)
    if len(rest) == 2 and rest[0] == "locations" and rest[1] in ds["locations"]:
        return api.location_detail(ds, rest[1])
    if len(rest) == 2 and rest[0] == "health" and rest[1] in ("up", "fast", "safe"):
        return api.health_detail(ds, rest[1], int(query.get("window_days", ["7"])[0]))
    if rest == ["capacity"]:
        return api.capacity_detail(ds)
    if len(rest) == 2 and rest[0] == "value" and rest[1] in ("cost", "site_recovery", "speed"):
        return api.value_detail(ds, rest[1])
    return None


def agent_health():
    """The panel's check. The public demo with its questions closed says so, and no service is asked (R-PUBLIC-003)."""
    if deployment.is_public() and not deployment.limits().questions_open():
        return {"available": False, "model": None, "closed": True, "notice": deployment.NOTICES["closed"]}
    return l2_agent_e2_panel.health(generator.load_spec()["settings"])


def noc_get(rest, now, enable):
    if rest == ["agent", "health"]:
        return agent_health()
    nd = noc.build(now, enable)
    if rest == ["wall"]:
        return noc.wall(nd)
    if rest == ["incidents"]:
        return noc.incident_list(nd)
    if len(rest) == 2 and rest[0] == "incidents":
        return noc.incident_detail(nd, rest[1])
    if len(rest) == 2 and rest[0] == "clusters":
        return noc.cluster_detail(nd, rest[1])
    if rest == ["shift"]:
        return noc.shift_view(nd)
    if rest == ["history"]:
        return noc.STATE.history
    return None


def l2_get(rest, now, enable, query):
    st = generator.load_spec()["settings"]
    q = lambda k, d=None: query.get(k, [d])[0]
    window = q("window", "24h")
    if window not in l2_inventory_tree.WINDOWS:
        raise ValueError("window must be one of " + ", ".join(l2_inventory_tree.WINDOWS))
    if rest == ["agent", "health"]:
        return agent_health()
    if rest == ["tree"]:
        return l2_monitor.tree(now, q("view", "compute"), q("node", "estate"), q("activity", "monitor"), q("pillar", "summary"), window, enable)
    if rest == ["search"]:
        return l2_monitor.search(q("q", ""), enable)
    if len(rest) == 4 and rest[0] == "monitor":
        view, obj, pillar = rest[1], rest[2], rest[3]
        if pillar == "summary":
            return l2_monitor.summary(now, view, obj, window, enable)
        g = q("group_by")
        if g and g not in GROUP_ATTRS:
            raise ValueError("group_by must be one of " + ", ".join(GROUP_ATTRS))
        cls = q("class")
        if (cls or q("at")) and pillar not in ("performance", "capacity"):
            raise ValueError("class and at apply to the performance and capacity tabs only")
        return l2_monitor.pillar_view(now, view, obj, pillar, window, g, enable, cls, q("at"))
    if len(rest) == 4 and rest[0] == "improve":
        return l2_improve.view(now, rest[1], rest[2], rest[3], q("window", "30d"), enable)
    if rest == ["cases"]:
        return l2_cases.list_cases(now, q("object", "estate"), enable)
    if len(rest) == 2 and rest[0] == "cases":
        return l2_cases.detail(now, rest[1], enable)
    if rest == ["log-validation"]:
        return l2_cases.log_validation(q("message", ""), st)
    if rest == ["rules", "drafts"]:
        return l2_cases.rule_drafts(now, enable)
    if rest == ["findings"]:
        return l2_monitor.findings(now, enable)
    if rest == ["policies"]:
        return l2.policies(enable)
    if rest == ["configuration"]:
        return l2.configuration(now, enable)
    if rest == ["calendar"]:
        return l2.calendar(now, enable)
    if rest == ["decisions"]:
        return l2.decisions(now, enable)
    if rest == ["thresholds"]:
        return [{"id": k, **v, **l2.STATE.thresholds.get(k, {})} for k, v in l2.THRESHOLDS.items()]
    if len(rest) == 3 and rest[0] == "thresholds" and rest[2] == "replay" and rest[1] in l2.THRESHOLDS:
        return l2.replay(now, rest[1], float(query.get("value", ["50"])[0]), st)
    return None


GROUP_ATTRS = ("host_model", "esxi_build", "firmware", "class_of_service", "environment", "guest_os", "tools_version", "vcpu_band")


def capacity_get(rest, now, enable, query):
    st = generator.load_spec()["settings"]
    if rest == ["week"]:
        return capacity.week(now, enable)
    if rest == ["groups"]:
        return capacity.groups_view(now, enable)
    if len(rest) == 2 and rest[0] == "groups":
        return capacity.group_detail(now, rest[1], enable)
    if rest == ["demand"]:
        return capacity.demand(now, enable)
    if rest == ["plan"]:
        return capacity.plan_view(now, enable)
    if rest == ["waste"]:
        return capacity.waste_view(now, enable)
    if rest == ["what-if", "refresh"]:
        g = lambda k, d: query.get(k, [d])[0]
        return capacity.what_if_refresh(capacity.build(now, enable), g("location", "ld"), int(g("replace", "90")), int(g("new", "75")))
    if rest == ["what-if", "host"]:
        g = lambda k, d: query.get(k, [d])[0]
        cls = g("class", "silver")
        if cls not in capacity.CLASSES:
            raise ValueError("class must be gold, silver or bronze")
        return capacity.planning_six_numbers(cls, int(g("cores", "64")), float(g("base_ghz", "2.5")), float(g("memory_gb", "768")), st)
    return None


PAGES = {"/docs": "/docs/index.html", "/capacity": "/capacity/index.html", "/capacity/clusters": "/capacity/clusters.html", "/capacity/demand": "/capacity/demand.html",
         "/capacity/what-if": "/capacity/what-if.html", "/capacity/plan": "/capacity/plan.html", "/capacity/waste": "/capacity/waste.html",
         "/exec": "/exec/index.html", "/noc": "/noc/index.html", "/noc/wall": "/noc/wall.html",
         "/noc/alerts": "/noc/alerts.html", "/noc/shift": "/noc/shift.html"}


def allowed_hosts(public: bool, environ=None) -> tuple[list[str], bool]:
    """PCM's configured host list (PCM_ALLOWED_HOSTS, comma separated names without a port) and whether any IP address
    literal is also accepted. Unset: this machine's own names, any IP address literal (a rebinding page needs a name),
    and, in the public demo, the Vercel names of the project."""
    env = os.environ if environ is None else environ
    listed = [h.strip().lower() for h in (env.get("PCM_ALLOWED_HOSTS") or "").split(",") if h.strip()]
    if listed:
        return listed, False
    hosts = ["localhost"]
    if public:
        hosts += [h.lower() for h in (env.get("VERCEL_URL"), env.get("VERCEL_PROJECT_PRODUCTION_URL"), env.get("VERCEL_BRANCH_URL")) if h]
    return hosts, True


def _host_name(netloc: str) -> str:
    netloc = netloc.strip().lower()
    if netloc.startswith("["):
        return netloc[1:].split("]")[0]
    return netloc.rsplit(":", 1)[0] if netloc.count(":") == 1 else netloc


def _listed(netloc: str, hosts: list[str], ips: bool, public: bool) -> bool:
    name = _host_name(netloc)
    if name in hosts or (public and name.endswith(".vercel.app")):
        return True
    if ips:
        try:
            ipaddress.ip_address(name)
            return True
        except ValueError:
            return False
    return False


def write_refusal(headers, public: bool, environ=None) -> tuple[int, str] | None:
    """Why a write is refused, or None (R-PCMSEC-001, SEC-9). Every refusal is 403. A write needs the JSON content type
    (a cross-site form or text/plain post cannot set it without a preflight), an Origin that is absent or on the host
    list, and a Host on the list."""
    hosts, ips = allowed_hosts(public, environ)
    ctype = (headers.get("Content-Type") or "").split(";")[0].strip().lower()
    if ctype != "application/json":
        return 403, "a write must be sent as application/json"
    if not _listed(headers.get("Host") or "", hosts, ips, public):
        return 403, "this host name is not allowed"
    origin = headers.get("Origin")
    if origin is not None and not _listed(urlparse(origin).netloc, hosts, ips, public):
        return 403, "a write must come from this site"
    return None


MAX_BODY_BYTES = 1048576  # R-PCMSEC-003: the largest request body PCM reads
SECURITY_HEADERS = (
    ("X-Content-Type-Options", "nosniff"),
    ("Content-Security-Policy", "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; "
                                "img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"),
)


def read_timeout(environ=None) -> float:
    """Seconds a connection may stay silent before it is closed: PCM_READ_TIMEOUT_SECONDS, 30 by default (R-PCMSEC-003)."""
    env = os.environ if environ is None else environ
    try:
        value = float(env.get("PCM_READ_TIMEOUT_SECONDS") or 30)
    except ValueError:
        return 30.0
    return value if value > 0 else 30.0


def content_length(raw) -> int | None:
    """The body length a header states, or None when it is not made only of the ASCII digits 0 to 9 (R-PCMSEC-003).
    An absent header is 0."""
    if raw is None or raw == "":
        return 0
    return int(raw) if raw.isascii() and re.fullmatch(r"[0-9]+", raw) else None


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        self.timeout = read_timeout()  # StreamRequestHandler applies it to the connection: a silent client is dropped
        super().setup()

    def end_headers(self):
        for name, value in SECURITY_HEADERS:  # every response, errors from the base class included
            self.send_header(name, value)
        super().end_headers()

    def log_message(self, *args):  # quiet
        pass

    def send(self, code, body: bytes, ctype: str):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        if deployment.is_public():  # the public demo is not indexed until the author says so (R-PUBLIC-001)
            self.send_header("X-Robots-Tag", "noindex, nofollow")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass  # the browser left the page before the answer arrived

    def do_GET(self):
        u = urlparse(self.path)
        if deployment.is_public():
            if deployment.is_live_path(u.path):  # never loaded, so never answered (R-PUBLIC-004)
                return self.send(404, b'{"error":"not found"}' if u.path.startswith("/api/") else b"not found",
                                 "application/json" if u.path.startswith("/api/") else "text/plain")
            if u.path == "/robots.txt":
                return self.send(200, b"User-agent: *\nDisallow: /\n", "text/plain")
        if u.path == "/health":  # the outside check's address: no model call, no store write (R-WS-028)
            return self.send(200, json.dumps(deployment.health()).encode(), "application/json")
        if u.path.startswith("/api/"):
            try:
                data = route(u.path, parse_qs(u.query))
            except ValueError as e:
                return self.send(400, json.dumps({"error": str(e)}).encode(), "application/json")
            if data is None:
                return self.send(404, b'{"error":"not found"}', "application/json")
            return self.send(200, json.dumps(data).encode(), "application/json")
        path = u.path.rstrip("/") or "/exec"
        if path.startswith("/noc/alert/"):
            path = "/noc/alert.html"
        if path == "/l2" or (path.startswith("/l2/") and not path.endswith((".js", ".css"))):
            path = "/l2/index.html"  # one shell for every L2 page: the frame reads the address (frame.md)
        if path.startswith("/docs/") and path.count("/") == 3:
            path = "/docs/object.html"
        if path.startswith("/capacity/group/"):
            path = "/capacity/group.html"
        path = PAGES.get(path, path)
        f = page_file(path)
        if f is None:
            return self.send(404, b"not found", "text/plain")
        ctype = mimetypes.guess_type(f.name)[0] or "application/octet-stream"
        body = f.read_bytes()
        if f.suffix == ".html" and os.environ.get("PCM_DEMO_SWITCHER") != "0":
            # Demo only: a thin role switcher on every page. The generated pages stay untouched.
            body = body.replace(b"</body>", b'<script src="/demo/switcher.js"></script></body>', 1)
        return self.send(200, body, ctype)


    def public_gate(self, parts, body) -> dict | None:
        """Public mode: the checks before any model call. Returns the notice to answer with, or None to go on (R-PUBLIC-003)."""
        if parts[1] not in ("l2", "noc") or parts[2:] not in (["agent", "ask"], ["agent", "topic"]):
            return None
        question = body.get("question") if parts[2:] == ["agent", "ask"] else None
        if question is not None and not isinstance(question, str):
            return None  # the panel answers 400 for a body of another shape
        why = deployment.limits().check(deployment.caller_address(self.headers, self.client_address[0]), question)
        if why is None:
            return None
        if parts[2:] == ["agent", "topic"]:  # no decision: the panel continues the topic, and no model is called
            return {"continues": None, "by": None, "source": "closed", "reason": why, "notice": deployment.NOTICES[why]}
        return deployment.notice(why)

    def request_address(self) -> str:
        """Where the write came from: the platform's header in the public demo, nginx's X-Forwarded-For on the lab VM when nginx
        (on the same machine) is the peer, else the peer. A header sent by any other peer is not believed."""
        peer = self.client_address[0]
        if deployment.is_public():
            return deployment.caller_address(self.headers, peer)
        forwarded = self.headers.get("X-Forwarded-For")
        if forwarded and peer in ("127.0.0.1", "::1"):
            return forwarded.split(",")[0].strip()
        return peer

    def do_POST(self):
        u = urlparse(self.path)
        parts = [p for p in u.path.split("/") if p]
        if deployment.is_public() and deployment.is_live_path(u.path):
            return self.send(404, b'{"error":"not found"}', "application/json")
        if parts[:2] not in (["api", "noc"], ["api", "l2"], ["api", "capacity"]):
            return self.send(404, b'{"error":"not found"}', "application/json")
        refusal = write_refusal(self.headers, deployment.is_public())
        if refusal:
            return self.send(refusal[0], json.dumps({"error": refusal[1]}).encode(), "application/json")
        length = content_length(self.headers.get("Content-Length"))
        if length is None or length > MAX_BODY_BYTES:  # answered from the header alone: no body is read (R-PCMSEC-003)
            self.close_connection = True
            return self.send(400 if length is None else 413,
                             json.dumps({"error": "bad Content-Length" if length is None else "the request is above 1 MB"}).encode(),
                             "application/json")
        store.set_client(self.request_address())
        q = parse_qs(u.query)
        try:
            body = json.loads(self.rfile.read(length) or b"{}")
        except json.JSONDecodeError:
            return self.send(400, b'{"error":"bad json"}', "application/json")
        public = deployment.is_public() and isinstance(body, dict)
        if public:
            closed = self.public_gate(parts, body)
            if closed is not None:
                return self.send(200, json.dumps(closed).encode(), "application/json")
        if parts[2:] == ["_reset"]:
            noc.STATE.reset()
            l2.STATE.reset()
            l2_cases.STATE.reset()
            capacity.STATE.reset()
            return self.send(200, b'{"reset":true}', "application/json")
        now = generator.parse_now(q.get("now", [None])[0])
        enable = tuple(x for x in q.get("enable", [""])[0].split(",") if x)
        if parts[1] == "capacity":
            if parts[2:] != ["demand"]:
                return self.send(404, b'{"error":"not found"}', "application/json")
            code, data = capacity.add_demand(now, body, enable)
        elif parts[1] == "l2" and parts[2:3] == ["cases"]:
            code, data = l2_cases.act(now, parts[3:], body, enable)
        elif parts[1] == "l2" and parts[2:] == ["agent", "ask"]:
            code, data = l2_agent_e2_panel.ask(now, body, enable)
        elif parts[1] in ("l2", "noc") and parts[2:] == ["agent", "topic"]:
            code, data = l2_agent_e2_panel.topic(body)
        elif parts[1] == "l2" and parts[2:] == ["agent", "suggest"]:
            code, data = l2_agent_e2_panel.suggest(now, body, enable)
        elif parts[1] == "l2" and parts[2:3] == ["decisions"]:
            code, data = l2.act(now, ["monthly", *parts[2:]], body, enable)
        elif parts[1] == "l2":
            code, data = l2.act(now, parts[2:], body, enable)
        elif parts[1] == "noc" and parts[2:] == ["agent", "ask"]:
            code, data = noc_agent_e2_panel.ask(noc.build(now, enable), body)
        else:
            code, data = noc.act(noc.build(now, enable), parts[2:], body)
        if public and parts[1] in ("l2", "noc") and parts[2:] == ["agent", "ask"] and isinstance(data, dict):
            deployment.limits().spend(data.get("usage"))  # toward the day's ceiling
            data = deployment.with_ai_note(data)
        return self.send(code, json.dumps(data).encode(), "application/json")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8080)
    ap.add_argument("--host", default="127.0.0.1",
                    help="address to listen on; 127.0.0.1 by default. Use 0.0.0.0 on a lab VM (deploy/README.md): there is no sign-in yet.")
    args = ap.parse_args()
    deployment.check_start()  # public mode refuses to start with a VCF Operations setting present (R-PUBLIC-004)
    ThreadingHTTPServer((args.host, args.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
