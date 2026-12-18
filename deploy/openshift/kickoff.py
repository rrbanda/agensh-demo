#!/usr/bin/env python3
"""Post the worker's kickoff direct message once its router answers."""
import json
import os
import time
import urllib.error
import urllib.request

router = "http://agensh-worker:8645/healthz"
for attempt in range(60):
    try:
        with urllib.request.urlopen(router, timeout=3) as response:
            if response.status == 200:
                break
    except Exception:
        time.sleep(5)
else:
    raise SystemExit("router did not become ready")

password = os.environ["MATTERMOST_ADMIN_PASSWORD"]
brief = open("/kickoff/benchmark_brief.txt", encoding="utf-8").read().rstrip("\n")
template = open("/kickoff/kickoff.txt", encoding="utf-8").read()
message = template.replace("${TASK_BRIEF}", brief).rstrip("\n")
body = json.dumps({"login_id": "mmadmin", "password": password}).encode()
request = urllib.request.Request(
    "http://mattermost:8065/api/v4/users/login", data=body,
    headers={"Content-Type": "application/json"})
with urllib.request.urlopen(request, timeout=20) as response:
    token = response.headers["Token"]
    admin_id = json.load(response)["id"]

def api(method, path, payload=None):
    data = None if payload is None else json.dumps(payload).encode()
    req = urllib.request.Request(
        "http://mattermost:8065" + path, data=data, method=method,
        headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as response:
        raw = response.read()
        return json.loads(raw) if raw else None

worker_id = api("GET", "/api/v4/users/username/agensh-worker1")["id"]
channel_id = api("POST", "/api/v4/channels/direct", [admin_id, worker_id])["id"]
api("POST", "/api/v4/posts", {"channel_id": channel_id, "message": message})
print("[kickoff] direct message posted")
