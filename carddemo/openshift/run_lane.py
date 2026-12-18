"""Start (or stop) one CardDemo lane: wake its workers, kick them off, and stop them after HOURS.

    python3 run_lane.py start LANE WORKERS HOURS
    python3 run_lane.py stop LANE

start scales the lane's workers up, 30 seconds apart (Agensh's wake ramp), and once each worker's router is
ready sends it the kickoff as a direct message from the Mattermost administrator (the router waits for
that message). The run's start, size and length go to the ConfigMap carddemo-runs, which the scoreboard
reads to draw score over time. A Job in the cluster stops the lane after HOURS, so a run cannot outlive
its budget when this machine goes away; its service account may scale only that lane's workers.
"""
import base64
import json
import subprocess
import sys
import time
import urllib.request

NS = "agensh"


def oc(*args, input=None, check=True):
    return subprocess.run(["oc", "-n", NS, *args], input=input, capture_output=True, text=True, check=check).stdout


def mm_session():
    host = "https://" + oc("get", "route", "mattermost", "-o", "jsonpath={.spec.host}").strip()
    password = base64.b64decode(oc("get", "secret", "agensh-credentials",
                                   "-o", "jsonpath={.data.mattermost-admin-password}")).decode()
    req = urllib.request.Request(f"{host}/api/v4/users/login", method="POST",
                                 data=json.dumps({"login_id": "mmadmin", "password": password}).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        token, me = resp.headers["Token"], json.load(resp)

    def api(method, path, payload=None):
        r = urllib.request.Request(host + path, method=method,
                                   data=None if payload is None else json.dumps(payload).encode(),
                                   headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
        with urllib.request.urlopen(r, timeout=30) as resp:
            raw = resp.read()
            return json.loads(raw) if raw else None
    return me["id"], api


def timer(lane, workers, hours):
    names = [f"{lane}-worker-{i}" for i in range(1, workers + 1)]
    sa = f"{lane}-timer"
    docs = [
        {"apiVersion": "v1", "kind": "ServiceAccount", "metadata": {"name": sa}},
        {"apiVersion": "rbac.authorization.k8s.io/v1", "kind": "Role", "metadata": {"name": sa},
         "rules": [{"apiGroups": ["apps"], "resources": ["deployments/scale"], "resourceNames": names,
                    "verbs": ["get", "patch", "update"]}]},
        {"apiVersion": "rbac.authorization.k8s.io/v1", "kind": "RoleBinding", "metadata": {"name": sa},
         "roleRef": {"apiGroup": "rbac.authorization.k8s.io", "kind": "Role", "name": sa},
         "subjects": [{"kind": "ServiceAccount", "name": sa, "namespace": NS}]},
    ]
    end = int(time.time() + hours * 3600)
    # Sleep until an absolute end, so a restarted pod does not extend the run; retry the scale-down.
    script = (
        "import json,ssl,time,urllib.request\n"
        f"time.sleep(max(0, {end} - time.time()))\n"
        "tok=open('/var/run/secrets/kubernetes.io/serviceaccount/token').read()\n"
        "ctx=ssl.create_default_context(cafile='/var/run/secrets/kubernetes.io/serviceaccount/ca.crt')\n"
        f"for n in {names!r}:\n"
        f"    r=urllib.request.Request('https://kubernetes.default.svc/apis/apps/v1/namespaces/{NS}/deployments/'+n+'/scale',"
        "data=json.dumps({'spec':{'replicas':0}}).encode(),method='PATCH',"
        "headers={'Authorization':'Bearer '+tok,'Content-Type':'application/merge-patch+json'})\n"
        "    for t in range(10):\n"
        "        try:\n"
        "            urllib.request.urlopen(r,context=ctx,timeout=30).read(); print('stopped',n,flush=True); break\n"
        "        except Exception as e:\n"
        "            print('retry',n,e,flush=True); time.sleep(10)\n"
    )
    # The stack's NetworkPolicy keeps pods in the namespace; the timer alone may reach the API server.
    docs.append({"apiVersion": "networking.k8s.io/v1", "kind": "NetworkPolicy", "metadata": {"name": "lane-timer-api"},
                 "spec": {"podSelector": {"matchLabels": {"app": "lane-timer"}}, "policyTypes": ["Egress"],
                          "egress": [{"ports": [{"port": 443, "protocol": "TCP"}, {"port": 6443, "protocol": "TCP"}]}]}})
    docs.append({"apiVersion": "batch/v1", "kind": "Job", "metadata": {"name": f"{lane}-stop"},
                 "spec": {"backoffLimit": 2, "template": {"metadata": {"labels": {"app": "lane-timer"}}, "spec": {
                     "serviceAccountName": sa, "restartPolicy": "OnFailure",
                     "containers": [{"name": "stop", "command": ["python3", "-c", script],
                                     "image": "image-registry.openshift-image-registry.svc:5000/agensh/carddemo-task:latest",
                                     "resources": {"requests": {"cpu": "10m", "memory": "32Mi"}}}]}}}})
    oc("delete", "job", f"{lane}-stop", "--ignore-not-found")
    oc("apply", "-f", "-", input=json.dumps({"apiVersion": "v1", "kind": "List", "items": docs}))


def record(lane, workers, hours):
    raw = oc("get", "configmap", "carddemo-runs", "-o", "jsonpath={.data.runs}", check=False).strip()
    runs = json.loads(raw) if raw else {}
    runs[lane] = {"start": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "workers": workers, "hours": hours,
                  "model": "glm-53-flash", "harness": "pi"}
    cm = oc("create", "configmap", "carddemo-runs", f"--from-literal=runs={json.dumps(runs)}",
            "--dry-run=client", "-o", "yaml")
    oc("apply", "-f", "-", input=cm)


def start(lane, workers, hours):
    kickoff = oc("get", "configmap", f"{lane}-prompts", "-o", "jsonpath={.data.kickoff\\.txt}").strip()
    timer(lane, workers, hours)
    record(lane, workers, hours)
    admin_id, api = mm_session()
    for i in range(1, workers + 1):
        oc("scale", f"deploy/{lane}-worker-{i}", "--replicas=1")
        print(f"[wake] {lane}-worker-{i}", flush=True)
        if i < workers:
            time.sleep(30)
    for i in range(1, workers + 1):
        name = f"agensh-worker{i}"
        oc("wait", "pod", "-l", f"app={lane}-worker,worker={name}", "--for=condition=Ready", "--timeout=900s")
        user = api("GET", f"/api/v4/users/username/{name}")
        channel = api("POST", "/api/v4/channels/direct", [admin_id, user["id"]])
        api("POST", "/api/v4/posts", {"channel_id": channel["id"], "message": kickoff})
        print(f"[kickoff] {name}", flush=True)
    print(f"[run] {lane}: {workers} workers, stops in {hours}h")


def stop(lane):
    for d in oc("get", "deploy", "-l", f"lane={lane}", "-o", "name").split():
        oc("scale", d, "--replicas=0")
    oc("delete", "job", f"{lane}-stop", "--ignore-not-found")
    print(f"[run] {lane} stopped")


if __name__ == "__main__":
    if sys.argv[1] == "start":
        start(sys.argv[2], int(sys.argv[3]), float(sys.argv[4]))
    else:
        stop(sys.argv[2])
