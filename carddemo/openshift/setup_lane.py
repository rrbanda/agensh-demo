"""Prepare one CardDemo lane on the Agensh stack: repository, issue #1, channel, board, prompts, workers.

    python3 setup_lane.py LANE WORKERS SEED_DIR AGENSH_DIR

LANE is `carddemo-solo` (the single-agent baseline) or `carddemo` (the team). Each run starts clean: the
lane's repository is deleted and pushed again from SEED_DIR (so no earlier run's work is in its history),
the channel is emptied, and the workers' homes are cleared. The workers are created scaled to zero;
run_lane.py starts them.

Credentials are read from the cluster at run time (the stack's administrator token and Mattermost
password) and are never written to disk. Needs `oc` logged in to the cluster, with namespace `agensh`.
"""
import base64
import json
import pathlib
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request

NS = "agensh"
HERE = pathlib.Path(__file__).resolve().parent


def oc(*args, input=None):
    return subprocess.run(["oc", "-n", NS, *args], input=input, capture_output=True, text=True, check=True).stdout


def route(name):
    return "https://" + oc("get", "route", name, "-o", "jsonpath={.spec.host}").strip()


def request(method, url, headers, payload=None, ok=(200, 201, 204)):
    data = None if payload is None else json.dumps(payload).encode()
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={**headers, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            raw = resp.read()
            return resp.status, (json.loads(raw) if raw else None), resp.headers
    except urllib.error.HTTPError as err:
        if err.code in ok:
            return err.code, None, err.headers
        raise SystemExit(f"{method} {url}: HTTP {err.code}: {err.read()[:300]!r}")


def main():
    lane, workers, seed, agensh = sys.argv[1], int(sys.argv[2]), pathlib.Path(sys.argv[3]), sys.argv[4]
    names = [f"agensh-worker{i}" for i in range(1, workers + 1)]
    issue = json.loads((seed.parent / f"{seed.name}.issue1.json").read_text())

    # --- Gitea: a fresh repository from the seed, and issue #1.
    gitea = route("gitea")
    token = oc("exec", "deploy/secret-service", "--", "cat", "/data/tokens/admin.token").strip()
    gh = {"Authorization": f"token {token}"}
    _, me, _ = request("GET", f"{gitea}/api/v1/user", gh)
    request("DELETE", f"{gitea}/api/v1/repos/agensh/{lane}", gh, ok=(204, 404))
    request("POST", f"{gitea}/api/v1/orgs/agensh/repos", gh,
            {"name": lane, "private": True, "default_branch": "main", "auto_init": False})
    with tempfile.TemporaryDirectory() as tmp:
        work = pathlib.Path(tmp) / "repo"
        subprocess.run(["cp", "-R", str(seed), str(work)], check=True)
        git = ["git", "-C", str(work), "-c", "user.name=carddemo-seed", "-c", "user.email=seed@agensh.local"]
        subprocess.run([*git, "init", "-q", "-b", "main"], check=True)
        subprocess.run([*git, "add", "-A"], check=True)
        subprocess.run([*git, "commit", "-qm", "CardDemo: the mainframe sources, example nights and tools"], check=True)
        auth = base64.b64encode(f"{me['login']}:{token}".encode()).decode()
        subprocess.run([*git, "-c", f"http.extraHeader=Authorization: Basic {auth}", "push", "-q",
                        f"{gitea}/agensh/{lane}.git", "main"], check=True)
    request("POST", f"{gitea}/api/v1/repos/agensh/{lane}/issues", gh, issue)
    for name in names:  # write access for each worker (org members may only read a private repository)
        request("PUT", f"{gitea}/api/v1/repos/agensh/{lane}/collaborators/{name}", gh, {"permission": "write"})
    print(f"[gitea] agensh/{lane}: seeded, issue #1 open, {workers} collaborators")

    # --- Mattermost: the lane's channel, emptied, with the workers in it.
    mm = route("mattermost")
    password = base64.b64decode(oc("get", "secret", "agensh-credentials",
                                   "-o", "jsonpath={.data.mattermost-admin-password}")).decode()
    _, _, hdrs = request("POST", f"{mm}/api/v4/users/login", {}, {"login_id": "mmadmin", "password": password})
    mh = {"Authorization": f"Bearer {hdrs['Token']}"}
    _, team, _ = request("GET", f"{mm}/api/v4/teams/name/agensh", mh)
    _, channels, _ = request("GET", f"{mm}/api/v4/teams/{team['id']}/channels?per_page=200", mh)
    channel = next((c for c in channels if c["name"] == lane), None)
    if channel is None:
        _, channel, _ = request("POST", f"{mm}/api/v4/channels", mh, {
            "team_id": team["id"], "name": lane, "display_name": f"CardDemo ({lane})", "type": "O"})
    removed = 0
    while True:  # empty it: an earlier run's posts must not reach this run's workers
        _, posts, _ = request("GET", f"{mm}/api/v4/channels/{channel['id']}/posts?per_page=200", mh)
        ids = [i for i in posts.get("order") or [] if not str(posts["posts"][i].get("type") or "").startswith("system_")]
        if not ids:
            break
        for post_id in ids:
            request("DELETE", f"{mm}/api/v4/posts/{post_id}", mh)
            removed += 1
    for name in names:
        _, user, _ = request("GET", f"{mm}/api/v4/users/username/{name}", mh)
        request("POST", f"{mm}/api/v4/channels/{channel['id']}/members", mh, {"user_id": user["id"]})
    print(f"[mattermost] channel {lane} with {workers} workers ({removed} old posts removed)")

    # --- Board: the lane's board and its members (the board service reads BOARD_MEMBERS_JSON at start).
    env = json.loads(oc("get", "deploy", "board-service", "-o",
                        "jsonpath={.spec.template.spec.containers[0].env}"))
    members = json.loads(next((e["value"] for e in env if e["name"] == "BOARD_MEMBERS_JSON"), "{}") or "{}")
    if members.get(lane) != names:
        members[lane] = names
        oc("set", "env", "deploy/board-service", "BOARD_MEMBERS_JSON=" + json.dumps(members))
        oc("rollout", "status", "deploy/board-service", "--timeout=180s")
    print(f"[board] {lane}: {workers} members")

    # --- Prompts and workers.
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([sys.executable, str(HERE / "render_prompts.py"), agensh, lane, tmp], check=True,
                       stdout=subprocess.DEVNULL)
        cm = oc("create", "configmap", f"{lane}-prompts", f"--from-file={tmp}", "--dry-run=client", "-o", "yaml")
        oc("apply", "-f", "-", input=cm)
    yaml_text = subprocess.run([sys.executable, str(HERE / "gen_workers.py"), lane, str(workers)],
                               capture_output=True, text=True, check=True).stdout
    oc("apply", "-f", "-", input=yaml_text)
    # Clear the workers' homes and archives from earlier runs (a pod with the volume does it).
    paths = " ".join(f"/data/agents/{n} /data/trajectories/{n}" for n in names)
    print(oc("run", f"{lane}-clean", "--rm", "-i", "--restart=Never", "--image=docker.gitea.com/gitea:1.22.6",
             "--overrides", json.dumps({"spec": {
                 "securityContext": {"runAsUser": 0},
                 "affinity": {"podAffinity": {"requiredDuringSchedulingIgnoredDuringExecution": [{
                     "labelSelector": {"matchLabels": {"app": "board-service"}},
                     "topologyKey": "kubernetes.io/hostname"}]}},
                 "volumes": [{"name": "p", "persistentVolumeClaim": {"claimName": "profile"}}],
                 "containers": [{"name": "c", "image": "docker.gitea.com/gitea:1.22.6", "stdin": True,
                                 "command": ["sh", "-c", f"rm -rf {paths}; echo cleared"],
                                 "securityContext": {"runAsUser": 0},
                                 "volumeMounts": [{"name": "p", "mountPath": "/data"}]}]}}),
             "--command", "--", "true").strip().splitlines()[-1:])
    print(f"[workers] {workers} deployments for {lane}, scaled to 0")


if __name__ == "__main__":
    main()
