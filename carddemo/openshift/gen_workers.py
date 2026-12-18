"""Generate the worker Deployments of one CardDemo lane.

    python3 gen_workers.py LANE WORKERS > workers-LANE.yaml

LANE names the lane's repository, board and Mattermost channel (`carddemo-solo` for the single-agent
baseline, `carddemo` for the team), so two lanes never see each other's work. Workers are the Agensh
accounts agensh-worker1..N that the stack's bootstrap created.

Compared with the earlier hand-written deployments:
- each worker mounts only its own two token files, not the directory holding every account's tokens
  (the administrator's included);
- the MCP tool prefixes are set for the Pi harness (`mcp__board__board_write`, ...), so the role's tool
  names are real;
- a ten-minute grace period, so the session archive is written before the pod stops.
"""
import sys

import yaml

REGISTRY = "image-registry.openshift-image-registry.svc:5000/agensh"
MODEL = "publishers/prelude-maas/models/glm-53-flash"


def worker(lane, index, team_size):
    name = f"agensh-worker{index}"
    env = [
        ("AGENT_NAME", name), ("AGENT_HARNESS", "pi"), ("LLM_MODEL", MODEL), ("REASONING_EFFORT", "high"),
        ("ANTHROPIC_BASE_URL", "http://egress-proxy:4180/v1"), ("ANTHROPIC_API_KEY", f"local-proxy-{name}"),
        ("PI_PROVIDER_WIRE_API", "responses"),
        ("GITEA_HOST", "http://gitea:3000"), ("GITEA_ORG", "agensh"),
        ("GITEA_TOKEN_FILE", f"/run/agensh/tokens/agent-{name}.token"),
        ("MATTERMOST_HOST", "http://mattermost:8065"),
        ("MATTERMOST_TOKEN_FILE", f"/run/agensh/tokens/agent-{name}-mm.token"),
        ("TEAM_WORKERS", str(team_size)), ("TASK_CHANNEL_NAME", lane),
        ("BOARD_SERVICE_URL", "http://board-service:8660"), ("BOARD_IDS", lane),
        ("MCP_BOARD", "mcp__board__"), ("MCP_GITEA", "mcp__gitea__"), ("MCP_MATTERMOST", "mcp__mattermost__"),
        ("ACP_IDENTITY_FILE", "/run/agensh/identity/current.json"),
        ("BENCHMARK_BRIEF_FILE", "/opt/skills/prompts/benchmark_brief.txt"),
        ("ROLE_PROMPT_FILE", "/opt/skills/prompts/agents.md"),
        # The same context budget for every lane: compaction at 80% of 160k tokens, tool output cut at 64 KiB.
        # (Agensh's defaults, 272k and 1 MiB, cost about twice as much per request on a shared token limit.)
        ("PROMPT_TOKENS", "160000"), ("COMPACT_FRACTION", "0.8"), ("TOOL_OUTPUT_BYTES", "65536"),
    ]
    profile = lambda path, mount, ro=False: {  # noqa: E731
        "name": "profile", "mountPath": mount, "subPath": path, **({"readOnly": True} if ro else {})}
    return {
        "apiVersion": "apps/v1", "kind": "Deployment",
        "metadata": {"name": f"{lane}-worker-{index}", "labels": {"app": f"{lane}-worker", "lane": lane}},
        "spec": {
            "replicas": 0,  # the run's driver scales the lane up
            "selector": {"matchLabels": {"app": f"{lane}-worker", "worker": name}},
            "strategy": {"type": "Recreate"},
            "template": {
                "metadata": {"labels": {"app": f"{lane}-worker", "lane": lane, "worker": name}},
                "spec": {
                    # The stack's data volume is ReadWriteOnce: workers run on the board service's node.
                    "affinity": {"podAffinity": {"requiredDuringSchedulingIgnoredDuringExecution": [{
                        "labelSelector": {"matchLabels": {"app": "board-service"}},
                        "topologyKey": "kubernetes.io/hostname"}]}},
                    "securityContext": {"fsGroup": 10000},
                    "terminationGracePeriodSeconds": 600,
                    "automountServiceAccountToken": False,
                    "initContainers": [{
                        "name": "prepare-home", "image": "docker.gitea.com/gitea:1.22.6",
                        "command": ["/bin/sh", "-c",
                                    "mkdir -p /data/home/group-messages /traj && chown -R 10000:10000 /data /traj"],
                        "securityContext": {"runAsUser": 0},
                        "volumeMounts": [profile(f"agents/{name}", "/data"), profile(f"trajectories/{name}", "/traj")],
                    }],
                    "containers": [
                        {
                            "name": "worker", "image": f"{REGISTRY}/carddemo-worker:latest",
                            "imagePullPolicy": "Always",
                            "env": [{"name": k, "value": v} for k, v in env],
                            # The entrypoint starts as root and drops the harness to uid 10000 (core/agent).
                            "securityContext": {"runAsUser": 0},
                            "resources": {"requests": {"cpu": "250m", "memory": "1Gi"}, "limits": {"memory": "3Gi"}},
                            "volumeMounts": [
                                profile(f"agents/{name}", "/opt/data"),
                                profile(f"trajectories/{name}", "/opt/trajectories"),
                                profile(f"identities/{name}", "/run/agensh/identity", ro=True),
                                profile(f"tokens/agent-{name}.token", f"/run/agensh/tokens/agent-{name}.token", ro=True),
                                profile(f"tokens/agent-{name}-mm.token", f"/run/agensh/tokens/agent-{name}-mm.token", ro=True),
                                {"name": "skills", "mountPath": "/opt/skills", "readOnly": True},
                                {"name": "acp", "mountPath": "/var/run/acp"},
                            ],
                        },
                        {
                            "name": "router", "image": f"{REGISTRY}/agensh-mini-router:latest",
                            "env": [
                                {"name": "AGENT_NAME", "value": name},
                                {"name": "GITEA_HOST", "value": "http://gitea:3000"},
                                {"name": "MYSQL_PASSWORD", "valueFrom": {"secretKeyRef": {
                                    "name": "agensh-credentials", "key": "mysql-password"}}},
                                {"name": "MYSQL_DSN", "value": "mysql://agensh:$(MYSQL_PASSWORD)@mysql:3306/agensh"},
                                {"name": "SECRET_SERVICE_URL", "value": "http://secret-service:8650"},
                                {"name": "SECRET_SERVICE_INTERNAL_AUTH", "valueFrom": {"secretKeyRef": {
                                    "name": "agensh-credentials", "key": "secret-service-auth"}}},
                                {"name": "ACP_SOCKET_PATH", "value": "/var/run/acp/agent.sock"},
                                {"name": "MINI_ROUTER_PORT", "value": "8645"},
                                {"name": "MATTERMOST_HOST", "value": "http://mattermost:8065"},
                                {"name": "KICKOFF_SENDER", "value": "mmadmin"},
                                {"name": "KICKOFF_WAIT_MS", "value": "1200000"},
                                {"name": "BOARD_SERVICE_URL", "value": "http://board-service:8660"},
                                {"name": "BOARD_IDS", "value": lane},
                            ],
                            "readinessProbe": {"httpGet": {"path": "/healthz", "port": 8645}, "periodSeconds": 10},
                            "securityContext": {"runAsUser": 10000},
                            "resources": {"requests": {"cpu": "50m", "memory": "128Mi"}, "limits": {"memory": "512Mi"}},
                            "volumeMounts": [
                                {"name": "acp", "mountPath": "/var/run/acp", "readOnly": True},
                                profile(f"agents/{name}/home/group-messages", "/opt/data/home/group-messages"),
                            ],
                        },
                    ],
                    "volumes": [
                        {"name": "profile", "persistentVolumeClaim": {"claimName": "profile"}},
                        {"name": "acp", "emptyDir": {}},
                        {"name": "skills", "projected": {"sources": [{"configMap": {"name": f"{lane}-prompts", "items": [
                            {"key": "agents.md", "path": "prompts/agents.md"},
                            {"key": "benchmark_brief.txt", "path": "prompts/benchmark_brief.txt"},
                            {"key": "kickoff.txt", "path": "prompts/kickoff.txt"},
                        ]}}]}},
                    ],
                },
            },
        },
    }


def main():
    lane, n = sys.argv[1], int(sys.argv[2])
    docs = [worker(lane, i, n) for i in range(1, n + 1)]
    print(yaml.safe_dump_all(docs, sort_keys=False), end="")


if __name__ == "__main__":
    main()
