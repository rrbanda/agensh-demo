#!/bin/sh
# Generate the hidden nights inside the cluster, in namespace agensh-scoring, with a random seed that is
# never printed or stored, and record the mainframe's outputs for them (carddemo-task image: run-cobol).
#   generate_hidden.sh [COUNT]        default 250 nights x 8 data sets = 2,000 checks
set -eu
COUNT=${1:-250}
IMG=image-registry.openshift-image-registry.svc:5000/agensh/carddemo-task:latest
oc -n agensh-scoring delete pod carddemo-hidden-gen --ignore-not-found >/dev/null
oc -n agensh-scoring run carddemo-hidden-gen --rm -i --restart=Never --image="$IMG" --overrides='{
  "spec": {"automountServiceAccountToken": false,
    "volumes": [{"name": "hidden", "persistentVolumeClaim": {"claimName": "carddemo-hidden"}}],
    "containers": [{"name": "gen", "image": "'"$IMG"'", "stdin": true,
      "command": ["sh", "-c", "rm -rf /hidden/scen /hidden/golden && SEED=$(od -An -N6 -tu8 /dev/urandom | tr -d \" \") && python3 /opt/reference/gen_scenarios.py /hidden/scen --count '"$COUNT"' --seed $SEED >/dev/null && unset SEED && python3 /opt/reference/record.py /opt/reference/bin /hidden/scen /hidden/golden --jobs 6 && python3 /opt/reference/score.py /hidden/golden /hidden/golden | head -1"],
      "env": [{"name": "HOME", "value": "/tmp"}],
      "resources": {"requests": {"cpu": "2", "memory": "2Gi"}},
      "volumeMounts": [{"name": "hidden", "mountPath": "/hidden"}]}]}}' --command -- true
