"""Give the hidden scorer a read-only identity, its script, and its schedule.

    python3 setup_scoring.py LANE [LANE ...]

Creates the Gitea user `carddemo-scorer` (if missing) with read access to each lane's repository, a token
for it in namespace agensh-scoring (secret gitea-scorer-token), the ConfigMap with score_main.sh, and the
CronJob for those lanes. The token is created in Gitea and written to the cluster directly; it is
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


def cronjob(lanes):
    """The scoring CronJob for these lanes: every 10 minutes, clone each lane's main (init container, with
    the read-only token) and score it (main container: no token, no service account, egress only to Gitea)."""
    img = "image-registry.openshift-image-registry.svc:5000/agensh/carddemo-score:latest"
    names = " ".join(lanes)
    clone = ("for lane in " + names + "; do "
             "git -c http.extraHeader=\"Authorization: token $(cat /token/token)\" clone -q --depth 1 "
             "http://gitea.agensh.svc:3000/agensh/$lane.git /src/$lane 2>/dev/null "
             "&& git -C /src/$lane rev-parse HEAD > /src/$lane/.sha && rm -rf /src/$lane/.git; done; ls /src")
    score = "for lane in " + names + "; do [ -d /src/$lane ] && sh /scripts/score_main.sh $lane; done; true"
    return {
        "apiVersion": "batch/v1", "kind": "CronJob", "metadata": {"name": "score-carddemo"},
        "spec": {"schedule": "*/10 * * * *", "concurrencyPolicy": "Forbid",
                 "successfulJobsHistoryLimit": 2, "failedJobsHistoryLimit": 3,
                 "jobTemplate": {"spec": {"backoffLimit": 0, "activeDeadlineSeconds": 1800, "template": {
                     "metadata": {"labels": {"app": "carddemo-scorer"}},
                     "spec": {
                         "restartPolicy": "Never", "automountServiceAccountToken": False,
                         # The results volume is ReadWriteOnce: score on the node where Mission Control reads it.
                         "affinity": {"podAffinity": {"requiredDuringSchedulingIgnoredDuringExecution": [{
                             "labelSelector": {"matchLabels": {"app": "mission-control"}},
                             "topologyKey": "kubernetes.io/hostname"}]}},
                         "initContainers": [{"name": "clone", "image": img, "command": ["sh", "-c", clone],
                                             "env": [{"name": "HOME", "value": "/tmp"}],
                                             "volumeMounts": [{"name": "src", "mountPath": "/src"},
                                                              {"name": "token", "mountPath": "/token", "readOnly": True}]}],
                         "containers": [{"name": "score", "image": img, "command": ["sh", "-c", score],
                                         "workingDir": "/tmp", "env": [{"name": "HOME", "value": "/tmp"}],
                                         "resources": {"requests": {"cpu": "2", "memory": "4Gi"}, "limits": {"memory": "8Gi"}},
                                         "volumeMounts": [{"name": "src", "mountPath": "/src", "readOnly": True},
                                                          {"name": "hidden", "mountPath": "/hidden", "readOnly": True},
                                                          {"name": "results", "mountPath": "/results"},
                                                          {"name": "scripts", "mountPath": "/scripts", "readOnly": True}]}],
                         "volumes": [{"name": "src", "emptyDir": {}},
                                     {"name": "token", "secret": {"secretName": "gitea-scorer-token"}},
                                     {"name": "hidden", "persistentVolumeClaim": {"claimName": "carddemo-hidden"}},
                                     {"name": "results", "persistentVolumeClaim": {"claimName": "carddemo-results"}},
                                     {"name": "scripts", "configMap": {"name": "carddemo-scoring-scripts"}}]}}}}}}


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
    oc("apply", "-f", "-", input=json.dumps(cronjob(lanes)), ns="agensh-scoring")
    print(f"[scoring] {USER}: read access to {', '.join(lanes)}; token, script and CronJob in agensh-scoring")


if __name__ == "__main__":
    main()
