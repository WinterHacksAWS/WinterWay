---
name: ww-handoff
description: WinterWay task briefs, completion reports, the task ledger and parallel worktree handling. Use when delegating, reporting or integrating work.
---

# Handoff

## Brief (orchestrator to agent)
Task ID, goal, requirement and test IDs, **the exact files it may edit**, acceptance check, any owner approval (quoted, for that action only).

## Report (agent to orchestrator), at most 15 lines
Follows PRD §18.3:

```
ID / status (done | blocked | partial)
PRD revision / requirement IDs / repository revision
Files modified and why; contract changes
Tests run / actual results / unrun checks
Limitations and risks
Blockers / next integration action and owner
```

## Ledger
`.claude/ledger.md`, written only by the orchestrator. Two active tasks never list the same file.

## Parallel work (only when two or more agents write at once)
Agents never commit, so results come back as patches.

1. A worktree holds **committed files only**, from the local `HEAD`. If the task depends on uncommitted work, ask the owner to commit first, or do not use a worktree.
2. Start each agent with `isolation: "worktree"`.
3. When it finishes, in its worktree: `git add -N .` then `git diff --binary HEAD > <temp dir>/<ID>.patch`.
4. Check the patch touches only the assigned files. In the main checkout: `git apply --check <patch>`, then `git apply <patch>`. One patch at a time, running `ww-verify` after each.
5. Cleanup, after verification: `git worktree remove --force <path>` (asks the owner, because it discards the worktree's files), then `git branch -d <worktree branch>`.

A worktree has no `node_modules`: run `npm ci` there before website tests.

The owner commits and pushes. Suggested branch name for a task: `ww/<ID>-<short-name>`.
