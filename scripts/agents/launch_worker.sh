#!/usr/bin/env bash
# Launch one worker agent in its own cmux workspace and git worktree.
#
#   scripts/agents/launch_worker.sh <task> <issue-number> [model]
#
# The worker runs `claude -w <task>` (Claude Code's built-in worktree: .claude/worktrees/<task>,
# branched from origin/main) in auto permission mode. It may not merge PRs or edit CI.
set -euo pipefail

task=${1:?task name, e.g. editor}
issue=${2:?GitHub issue number}
model=${3:-sonnet}
repo=$(git rev-parse --show-toplevel)

prompt="You are the worker agent 'agent-${task}' for edupymac, assigned GitHub issue #${issue}.
Follow the worker procedure in docs/agents/WORKFLOW.md exactly:
read CLAUDE.md, docs/agents/WORKFLOW.md, your section of docs/agents/CONTRACTS.md and 'gh issue view ${issue}';
run 'uv sync' and the tests; build your module test-first; open a PR that says 'Closes #${issue}';
then tell the leader with: cmux agent message edupymac-leader --from agent-${task} \"PR #<n> ready: <summary>\".
Wait for review messages and address them. Never merge, never edit leader-only files."

cmd=$(printf 'claude -w %q -n %q --model %q --permission-mode auto --disallowedTools %q %q -- %q' \
  "$task" "agent-$task" "$model" "Bash(gh pr merge *)" "Edit(.github/**)" "$prompt")

cmux new-workspace \
  --name "agent-${task}" \
  --description "issue #${issue} · ${model}" \
  --cwd "$repo" \
  --command "$cmd"
