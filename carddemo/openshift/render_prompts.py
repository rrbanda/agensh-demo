"""Render the workers' role prompt for a run without the Agensh skills runtime.

    python3 render_prompts.py AGENSH_DIR REPO OUT_DIR

The role is Agensh's own worker skill text (skills/library/worker.py, PROMPTS['agents']), unchanged except
for what the skills runtime would otherwise fill in:
- the task's parts ${WORKER_REQUIREMENTS}, ${WORKER_WORK_CYCLE} and ${WORKER_DELIVERY}, from pack/prompts/worker/;
- the Mattermost team and channel IDs, which this deployment does not expose: the channel name is used instead;
- the repository: issue #1 of `${GITEA_ORG}/<REPO>`.
The worker's entrypoint fills the rest (${AGENT_NAME}, ${TEAM_WORKERS}, ${GITEA_ORG}, ${TASK_CHANNEL_NAME},
${MCP_BOARD}, ${MCP_GITEA}, ${MCP_MATTERMOST}, ${BENCHMARK_BRIEF}, ${SKILL_BRIEFS}).
OUT_DIR receives agents.md, benchmark_brief.txt and kickoff.txt.
"""
import importlib.util
import pathlib
import sys

agensh, repo, out = pathlib.Path(sys.argv[1]), sys.argv[2], pathlib.Path(sys.argv[3])
pack = pathlib.Path(__file__).resolve().parent.parent / "pack" / "prompts"

# Read PROMPTS from the worker skill without importing the skills package (it needs the runtime's deps).
src = (agensh / "skills/library/worker.py").read_text()
start = src.index("PROMPTS = {")
namespace = {}
exec(compile(src[start:], "worker.py", "exec"), namespace)  # noqa: S102 - a literal dict of strings
role = namespace["PROMPTS"]["agents"]

for name in ("requirements", "work_cycle", "delivery"):
    role = role.replace("${WORKER_%s}" % name.upper(), (pack / "worker" / f"{name}.txt").read_text().strip())

role = role.replace(
    "Your team ID is `${MM_TEAM_ID}`; the `${TASK_CHANNEL_NAME}` channel ID is `${TASK_CHANNEL_ID}`.",
    "Find the channel by its name, `${TASK_CHANNEL_NAME}`, in team `${GITEA_ORG}`.",
)
role = role.replace(
    "- **gitea** — issue #1 is the task.",
    f"- **gitea** — the repository is `${{GITEA_ORG}}/{repo}`; its issue #1 is the task.",
)
left = sorted({part for part in ("${WORKER_", "${MM_TEAM_ID}", "${TASK_CHANNEL_ID}") if part in role})
if left:
    raise SystemExit(f"unfilled placeholders: {left}")
if f"/{repo}`" not in role:
    raise SystemExit("the repository line was not found in the worker role: the skill's text changed")

out.mkdir(parents=True, exist_ok=True)
(out / "agents.md").write_text(role)
(out / "benchmark_brief.txt").write_text((pack / "benchmark_brief.txt").read_text())
(out / "kickoff.txt").write_text(
    f"New task. Read issue 1 on agensh/{repo} and the shared board, then start: claim an area nobody has "
    "claimed, build it, check it against run-cobol, and merge it to main.\n")
print(f"rendered {out}/agents.md ({len(role)} chars), benchmark_brief.txt, kickoff.txt")
