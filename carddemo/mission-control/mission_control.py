"""Mission Control: the live screen of a CardDemo run, for the audience.

    python3 mission_control.py            # serves :8080 (/ and /api/state)

It reads, never writes:
- the hidden scorer's results (/results/<lane>.jsonl, the carddemo-results volume): checks identical to
  the mainframe over time, per data set;
- the run's start, size and length (ConfigMap carddemo-runs) and the workers running (pods), through the
  Kubernetes API with a service account that may only read those;
- each lane's shared board (board-service read_all, which moves no agent's read cursor);
- each lane's repository (Gitea, with the scorer's read-only token): commits on main, files touched, PRs;
- the model proxy's per-agent token usage (/usage).
What each agent is doing is inferred from the files its commits touch and from its CLAIM notes, by the
fixed table ACTIVITIES below, so a label can always be explained.
"""
import json
import os
import pathlib
import re
import ssl
import threading
import time
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

LANES = os.environ.get("LANES", "carddemo,carddemo-solo").split(",")
NS = os.environ.get("AGENSH_NAMESPACE", "agensh")
RESULTS = pathlib.Path(os.environ.get("RESULTS_DIR", "/results"))
GITEA = os.environ.get("GITEA_URL", f"http://gitea.{NS}.svc:3000")
BOARD = os.environ.get("BOARD_URL", f"http://board-service.{NS}.svc:8660")
PROXY = os.environ.get("PROXY_URL", f"http://egress-proxy.{NS}.svc:4180")
TOKEN_FILE = os.environ.get("GITEA_TOKEN_FILE", "/token/token")
SA = pathlib.Path("/var/run/secrets/kubernetes.io/serviceaccount")
HERE = pathlib.Path(__file__).resolve().parent

# What an agent's work is about, from the words in the files it touches and in its claims. First match wins.
ACTIVITIES = [
    ("Statements", r"statement|stmt|cbstm|html"),
    ("Interest", r"interest|intcalc|cbact04|discgrp|disclosure"),
    ("Posting & rejects", r"post|cbtrn02|reject|dalyrej|dailytran|dalytran|validat"),
    ("Report", r"report|tranrept|cbtrn03"),
    ("Merge & sort", r"combtran|merge|sort|systran"),
    ("Records & decimals", r"record|layout|copybook|zoned|decimal|overpunch|codec|field|cpy"),
    ("Testing & checks", r"test|check|compare|diff|verify|fixture"),
    ("Integration", r"build\.sh|run-batch|main\.java|pipeline|cycle|batch"),
    ("Reading the COBOL", r"cobol|\.cbl|legacy|study|analy|read"),
]


def get(url, headers=None, timeout=15, context=None):
    req = urllib.request.Request(url, headers=headers or {})
    with urllib.request.urlopen(req, timeout=timeout, context=context) as resp:
        return json.loads(resp.read() or b"null")


def kube(path):
    token = (SA / "token").read_text()
    ctx = ssl.create_default_context(cafile=str(SA / "ca.crt"))
    return get(f"https://kubernetes.default.svc{path}", {"Authorization": f"Bearer {token}"}, context=ctx)


def classify(text):
    text = text.lower()
    for label, pattern in ACTIVITIES:
        if re.search(pattern, text):
            return label
    return "Getting started"


def lane_runs():
    try:
        cm = kube(f"/api/v1/namespaces/{NS}/configmaps/carddemo-runs")
        return json.loads(cm["data"]["runs"])
    except Exception:
        return {}


def running_workers():
    out = {}
    try:
        pods = kube(f"/api/v1/namespaces/{NS}/pods?labelSelector=lane")["items"]
        for p in pods:
            lane = p["metadata"]["labels"].get("lane")
            ready = any(c.get("ready") for c in p.get("status", {}).get("containerStatuses", []) or [])
            if lane and ready and p["status"].get("phase") == "Running":
                out[lane] = out.get(lane, 0) + 1
    except Exception:
        pass
    return out


def scores(lane):
    path = RESULTS / f"{lane}.jsonl"
    rows = []
    if path.exists():
        for line in path.read_text().splitlines():
            try:
                rows.append(json.loads(line))
            except ValueError:
                pass
    return rows


def board(lane, viewer):
    try:
        q = urllib.parse.urlencode({"viewer": viewer})
        return get(f"{BOARD}/board/{lane}/read_all?{q}")["entries"]
    except Exception:
        return []


def gitea(lane):
    try:
        token = pathlib.Path(TOKEN_FILE).read_text().strip()
    except OSError:
        return {"commits": [], "pulls": []}
    h = {"Authorization": f"token {token}"}
    base = f"{GITEA}/api/v1/repos/agensh/{lane}"
    commits, pulls = [], []
    try:
        for c in get(f"{base}/commits?sha=main&limit=100&stat=false&files=true", h):
            commits.append({"sha": c["sha"][:8], "author": c["commit"]["author"]["name"],
                            "date": c["commit"]["author"]["date"],
                            "message": c["commit"]["message"].splitlines()[0][:120],
                            "files": [f.get("filename", "") for f in (c.get("files") or [])][:60]})
        for p in get(f"{base}/pulls?state=all&limit=50", h):
            pulls.append({"number": p["number"], "title": p["title"][:120], "user": p["user"]["login"],
                          "state": p["state"], "merged": bool(p.get("merged")),
                          "merged_by": (p.get("merged_by") or {}).get("login")})
    except Exception:
        pass
    return {"commits": commits, "pulls": pulls}


def usage():
    try:
        return get(f"{PROXY}/usage")
    except Exception:
        return {}


def agents(lane, workers, notes, repo, use):
    per = {f"agensh-worker{i}": {"name": f"agensh-worker{i}", "commits": 0, "merged": 0, "texts": [],
                                 "claim": "", "last": ""} for i in range(1, workers + 1)}
    for c in repo["commits"]:
        a = per.get(c["author"])
        if a:
            a["commits"] += 1
            a["texts"].append(" ".join(c["files"]) + " " + c["message"])
            a["last"] = max(a["last"], c["date"])
    for p in repo["pulls"]:
        a = per.get(p["user"])
        if a and p["merged"]:
            a["merged"] += 1
    for n in notes:
        a = per.get(n.get("thread_id") or n.get("agent") or "")
        if not a:
            continue
        if n.get("type") == "CLAIM":
            a["claim"] = str(n.get("content", ""))[:140]
        a["texts"].append(str(n.get("content", "")))
    tokens = (use.get("agents") or use.get("by_agent") or {}) if isinstance(use, dict) else {}
    out = []
    for a in per.values():
        recent = " ".join(a["texts"][-6:])
        t = tokens.get(a["name"], {}) if isinstance(tokens, dict) else {}
        out.append({"name": a["name"], "activity": classify(recent) if recent else "Waiting",
                    "claim": a["claim"], "commits": a["commits"], "merged": a["merged"],
                    "tokens": int((t.get("input_tokens") or 0) + (t.get("output_tokens") or 0))})
    return out


STATE = {"updated": None}


def refresh():
    runs, running, use = lane_runs(), running_workers(), usage()
    lanes = {}
    for lane in LANES:
        run = runs.get(lane, {})
        workers = int(run.get("workers") or (16 if lane == "carddemo" else 1))
        notes = board(lane, "agensh-worker1")
        repo = gitea(lane)
        lanes[lane] = {
            "run": run, "running": running.get(lane, 0), "scores": scores(lane),
            "notes": [{"id": n.get("id"), "type": n.get("type"), "who": n.get("thread_id") or n.get("agent"),
                       "content": str(n.get("content", ""))[:300], "at": n.get("created_at") or n.get("ts")}
                      for n in notes][-80:],
            "agents": agents(lane, workers, notes, repo, use),
            "commits": len(repo["commits"]), "pulls": len(repo["pulls"]),
            "merged": sum(p["merged"] for p in repo["pulls"]),
            "recent_commits": repo["commits"][:12],
        }
    team = use.get("team") if isinstance(use, dict) else None
    STATE.update({"updated": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "lanes": lanes,
                  "usage_team": team})


def loop():
    while True:
        try:
            refresh()
        except Exception as exc:  # keep serving the last good state
            STATE["error"] = str(exc)[:300]
        time.sleep(15)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _send(self, code, body, ctype):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path.startswith("/api/state"):
            self._send(200, json.dumps(STATE).encode(), "application/json")
        elif self.path in ("/", "/index.html"):
            self._send(200, (HERE / "index.html").read_bytes(), "text/html; charset=utf-8")
        elif self.path == "/healthz":
            self._send(200, b"ok", "text/plain")
        else:
            self._send(404, b"not found", "text/plain")


if __name__ == "__main__":
    threading.Thread(target=loop, daemon=True).start()
    ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("PORT", "8080"))), Handler).serve_forever()
