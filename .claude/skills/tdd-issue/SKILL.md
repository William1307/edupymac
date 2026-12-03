---
name: tdd-issue
description: Implement an edupymac GitHub issue test-first as a worker agent, open a PR and report to the leader. Use when given an issue number to build, e.g. "/tdd-issue 11".
---

Issue: #$ARGUMENTS. The full procedure is the worker procedure in `docs/agents/WORKFLOW.md`;
this is the checklist. Follow `CLAUDE.md` (one plain command per Bash call, files via Write/Edit).

1. `uv sync`, then `uv run pytest -q` must be green before you start.
2. `gh issue view $ARGUMENTS`, read your section of `docs/agents/CONTRACTS.md`, and
   summarize the acceptance criteria.
3. Write failing tests in `tests/test_<package>_*.py` and run them to see them fail.
4. Implement until `uv run pytest -q` passes. Stay in the files the issue lists.
5. `uv run ruff check .` and `uv run ruff format --check .`, and fix everything.
6. Push and `gh pr create` following `.github/pull_request_template.md`. The body says
   `Closes #$ARGUMENTS` and quotes test counts exactly as pytest printed them.
7. Tell the leader: `cmux agent message edupymac-leader --from agent-<task> "PR #<n> ready: <one line>"`.
8. Address review comments (`gh pr view <n> --comments`), push, and message the leader again.
9. When the leader reports the merge, confirm it with `gh pr view <n> --json state,mergedAt`,
   then stop.
