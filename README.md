# Off the mainframe by morning

A banking demo of [Agensh](https://github.com/microsoft/Agensh): a team of AI coding agents with nobody in
charge moves a card issuer's mainframe batch to a modern platform, on Red Hat OpenShift, without losing a
cent.

## The use case

Every night, a card issuer's mainframe posts the day's card transactions, charges interest and prints
customer statements. The code is decades-old COBOL, and the people who wrote it are retiring. Moving it
is one of the most expensive and risky projects a bank runs. The hard part is not translating the code.
It is **proving** that the new system produces exactly the same money, to the cent.

This demo hands that job to a team of agents. Every agent gets the same instructions and nobody assigns
roles. The team splits the work itself:

- reading the old code;
- decoding the data;
- rebuilding posting and interest;
- writing statements;
- testing;
- reviewing.

Every change is checked against the original COBOL, which keeps running beside the agents as the source
of truth.

What the audience sees:

- **A live score:** "N of 2,000 checks identical to the mainframe", for a team of agents against a single
  agent on the same clock.
- **Discoveries spreading:** for example, one agent finds that interest is *truncated, not rounded*, and
  the fix ripples through accounts, statements and reports as other agents pick it up.
- **Governance:** a money-policy question goes to the human owner, who decides live. Every change is a
  reviewed pull request.
- **The proof:** the same night's data runs through the mainframe code and through the agents' system
  side by side, with zero differences.
- **Safety:** everything runs inside the bank's own OpenShift cluster. The model is served on the cluster,
  agents are isolated, and nothing leaves the cluster.

The codebase is [AWS CardDemo](https://github.com/aws-samples/aws-mainframe-modernization-carddemo)
(Apache-2.0), the public sample the industry uses to compare mainframe modernization approaches.

## What is in this repository

| Path | What it is |
|---|---|
| [`docs/DESIGN.md`](docs/DESIGN.md) | The full demo design: audience, use case, scoring, Agensh configuration, OpenShift architecture, running order, plan, risks |
| [`carddemo/`](carddemo/README.md) | The task. `reference/` is the hidden scoring oracle: the original COBOL batch on GnuCOBOL, a scenario generator, and a scorer with 2,000 checks. `calibration/` is a rig that measures what a single agent achieves alone |
| [`deploy/openshift/`](deploy/openshift) | The Agensh stack on OpenShift: Gitea, Mattermost, shared board, identity service and model proxy |

## Status

| Phase | State |
|---|---|
| 0. Scoring oracle + single-agent baseline | Oracle done and validated (re-recording gives 2,000/2,000; a one-word rounding change fails 116/160). Single-agent baseline to be rerun on a model key with its own quota |
| 1. Agensh task pack: issue #1, skills, 1 vs 16 agent runs | Not started |
| 2. OpenShift: task image, skills runtime on Kubernetes, Tekton scoring, security hardening | Not started |
| 3. Mission Control dashboard and the side-by-side finale | Not started |
| 4. Rehearsals and a recorded backup run | Not started |

Known gaps in `deploy/openshift`, to fix before any audience sees it (see `docs/DESIGN.md` §5):
- every worker can read every token;
- Mattermost open sign-up;
- Gitea can be browsed without signing in;
- root containers;
- unrestricted proxy egress;
- hardcoded cluster hostnames.

## Quick start: the scoring oracle

Needs Podman and a checkout of CardDemo at commit `59cc6c2`:

```sh
git clone https://github.com/aws-samples/aws-mainframe-modernization-carddemo carddemo-src
git -C carddemo-src checkout 59cc6c2fd7ebd7ef7925cad552a01a4b8b6e4d5e
podman build -t carddemo-reference:local -f carddemo/reference/Containerfile carddemo/reference
python3 carddemo/reference/gen_scenarios.py work/scen --count 250 --seed 12345
podman run --rm --network none -v $PWD/carddemo-src/app:/src:ro -v $PWD/carddemo/reference:/ref:ro \
  -v $PWD/work:/c carddemo-reference:local \
  sh -c 'sh /ref/build.sh /src /ref /tmp/bin && python3 /ref/record.py /tmp/bin /c/scen /c/golden'
```

`carddemo/README.md` explains how to score a rebuild, what the reference deliberately does differently
from z/OS, and the real defects in CardDemo that agents are expected to discover.

## Deploying the stack

```sh
export AGENSH_DIR=/path/to/Agensh      # a checkout of the Agensh repository
export UPSTREAM_TOKEN=...              # the model gateway key, never written to a file
sh deploy/openshift/apply.sh
```

## Credits and licenses

- This repository: MIT (see `LICENSE`).
- AWS CardDemo: Apache-2.0, Amazon.com, Inc. or its affiliates. It is not copied here; the oracle builds
  it from a pinned checkout.
- `carddemo/reference/stubs/` comes from
  [forge-carddemo-cobol-to-java](https://github.com/ltoscano/forge-carddemo-cobol-to-java) (Apache-2.0);
  see `carddemo/reference/NOTICE`.
- Agensh: MIT, Microsoft.
