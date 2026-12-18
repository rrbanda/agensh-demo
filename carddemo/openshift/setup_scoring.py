"""Give the hidden scorer a read-only identity, its script, and its schedule.

    python3 setup_scoring.py LANE [LANE ...]

Creates the Gitea user `carddemo-scorer` (if missing) with read access to each lane's repository, a token
for it in namespace agensh-scoring (secret gitea-scorer-token), the ConfigMap with score_main.sh, and the
CronJob (scoring-cronjob.yaml). The token is created in Gitea and written to the cluster directly; it is
never printed or written to disk. Run after setup_lane.py, and after generate_hidden.sh.
"""
import base64
import json
import pathlib
import secrets
import subprocess
import sys
import urllib.error
import urllib.request

HERE = pathlib.Path(__file__).resolve().parent
USER = "carddemo-scorer"


def oc(*args, input=None, ns="agensh"):
    return subprocess.run(["oc", "-n", ns, *args], input=input, capture_output=True, text=True, check=True).stdout


def call(method, url, headers, payload=None, ok=(200, 201, 204)):
    req = urllib.request.Request(url, method=method, data=None if payload is None else json.dumps(payload).encode(),
                                 headers={**headers, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            raw = resp.read()
            return resp.status, json.loads(raw) if raw else None
    except urllib.error.HTTPError as err:
        if err.code in ok:
            return err.code, None
        raise SystemExit(f"{method} {url}: HTTP {err.code}: {err.read()[:300]!r}")


def main():
    lanes = sys.argv[1:]
    gitea = "https://" + oc("get", "route", "gitea", "-o", "jsonpath={.spec.host}").strip()
    admin = {"Authorization": "token " + oc("exec", "deploy/secret-service", "--", "cat", "/data/tokens/admin.token").strip()}
    password = secrets.token_urlsafe(24)
    status, _ = call("GET", f"{gitea}/api/v1/users/{USER}", admin, ok=(200, 404))
    if status == 404:
        call("POST", f"{gitea}/api/v1/admin/users", admin, {
            "username": USER, "email": f"{USER}@agensh.local", "password": password,
            "must_change_password": False, "visibility": "private"})
    else:  # a fresh password, so that a fresh token can be made with it
        call("PATCH", f"{gitea}/api/v1/admin/users/{USER}", admin,
             {"login_name": USER, "source_id": 0, "password": password, "must_change_password": False})
    basic = {"Authorization": "Basic " + base64.b64encode(f"{USER}:{password}".encode()).decode()}
    call("DELETE", f"{gitea}/api/v1/users/{USER}/tokens/scoring", basic, ok=(204, 404))
    _, tok = call("POST", f"{gitea}/api/v1/users/{USER}/tokens", basic,
                  {"name": "scoring", "scopes": ["read:repository"]})
    for lane in lanes:
        call("PUT", f"{gitea}/api/v1/repos/agensh/{lane}/collaborators/{USER}", admin, {"permission": "read"})
    secret = oc("create", "secret", "generic", "gitea-scorer-token", f"--from-literal=token={tok['sha1']}",
                "--dry-run=client", "-o", "yaml", ns="agensh-scoring")
    oc("apply", "-f", "-", input=secret, ns="agensh-scoring")
    cm = oc("create", "configmap", "carddemo-scoring-scripts", f"--from-file={HERE / 'score_main.sh'}",
            "--dry-run=client", "-o", "yaml", ns="agensh-scoring")
    oc("apply", "-f", "-", input=cm, ns="agensh-scoring")
    oc("apply", "-f", str(HERE / "scoring-cronjob.yaml"), ns="agensh-scoring")
    print(f"[scoring] {USER}: read access to {', '.join(lanes)}; token, script and CronJob in agensh-scoring")


if __name__ == "__main__":
    main()
