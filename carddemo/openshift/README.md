# Running CardDemo on OpenShift

Everything for a CardDemo run on the Agensh stack in `deploy/openshift` (namespace `agensh`), with hidden
scoring in namespace `agensh-scoring`. Needs `oc` logged in with rights in both namespaces, an Agensh
checkout (`AGENSH_DIR`), CardDemo at commit `59cc6c2`, and Podman (to record the seed's examples).

| Step | Command | What it does |
|---|---|---|
| 1 | `AGENSH_DIR=... sh start-builds.sh CARDDEMO` | Builds `carddemo-task` (Java 21 + COBOL behind `run-cobol`), `carddemo-score` (JDK only) and `carddemo-worker` (Agensh worker, Pi, on the task image) |
| 2 | `oc apply -f scoring.yaml` then `sh generate_hidden.sh 250` | Scoring namespace, volumes, egress policy. 250 hidden nights from a random seed nobody sees, with the mainframe's outputs |
| 3 | `sh ../seed/make_seed.sh CARDDEMO EXAMPLES SEED_DIR` | The team's starting repository (issue #1 as README, sources, example nights, tools) |
| 4 | `python3 setup_lane.py cd-solo-r1 1 SEED_DIR AGENSH_DIR`, and `cd-team-r1 16` | Per lane: a fresh repository with issue #1, channel, board members, rendered role prompt, workers at 0 replicas |
| 5 | `python3 setup_scoring.py SOLO_LANE TEAM_LANE` | Read-only Gitea user for the scorer, its token (scoring namespace only), the scoring CronJob (every 10 min) |
| 6 | `python3 run_lane.py start LANE WORKERS HOURS` | Wakes the workers 30 s apart, sends each its kickoff, records the run, arms a stop timer in the cluster |

Results: `/results/<lane>.jsonl` on the `carddemo-results` volume (one line per new commit of `main`:
checks identical, per data set, nights fully identical), and `/results/<lane>/latest` (the rebuild's outputs
for the proof page).

## What differs from the earlier hand-written deployment

- Each worker mounts only its own two token files, not the directory holding every account's tokens.
- The MCP tool prefixes are set for Pi (`mcp__board__`), so the tool names in the role are real.
- The hidden nights and the scorer live in a namespace the agents cannot reach. The rebuild runs in a
  container with no credentials, whose egress reaches only Gitea.
- Every run starts from a fresh repository, so no earlier run's work is in its history.
- Both lanes get the same context budget (`PROMPT_TOKENS=160000`, `TOOL_OUTPUT_BYTES=65536`). The
  model proxy retries throttled requests for about 80 s (`UPSTREAM_RETRY_ATTEMPTS=10`).
- The lanes run one after the other, not at the same time: they share one per-minute token limit, and
  a concurrent race would let the team starve the single agent.

## One set of lanes per run

Every run gets new lane names (`cd-team-r1`, `cd-solo-r1`, then `-r2`, …): a new repository, board,
channel and set of workers. Board notes are kept in the stack's database, so a rerun on the same lane
would show the new workers the old run's claims. (The first team run on lane `carddemo` was stopped after
five minutes for exactly that reason: an agent's unfounded claim, "examples all pass", was already on its
board.)
