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

# The role goes in the system prompt so the slash command's argument is just the issue number.
role="You are the worker agent 'agent-${task}' for edupymac (use --from agent-${task} when you
message the leader). Never merge, never edit leader-only files."

cmd=$(printf 'claude -w %q -n %q --model %q --permission-mode auto --disallowedTools %q %q --append-system-prompt %q -- %q' \
  "$task" "agent-$task" "$model" "Bash(gh pr merge *)" "Edit(.github/**)" "$role" "/tdd-issue ${issue}")

cmux new-workspace \
  --name "agent-${task}" \
  --description "issue #${issue} · ${model}" \
  --cwd "$repo" \
  --command "$cmd"
