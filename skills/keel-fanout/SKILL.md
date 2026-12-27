---
name: keel-fanout
description: "Run a parallel group [Pn] of an APPROVED keel plan — one session per task, then a model-free reduction that checks every output contract (FANOUT: PASS|FAIL). Use when the approved plan has a parallel group and the user asked for, or approved, parallel execution."
---

# /keel:fanout — the diamond (SOP-8)

Arguments: `<P1> [--prompt|--reduce]`.

Preconditions, all checked by the script: `PLAN.md` is `APPROVED`, `GRAPH: OK`, every
task in the group has an output contract (file, shape, `check:`), at most `FANOUT_MAX`
tasks (default 4).

In Oh My Pi, set `KEEL` to the plugin root two levels above this skill file before running the commands. Use `AGENT_BACKEND=omp` for fresh OMP sessions.

```bash
KEEL="${KEEL:-${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/keel}}"
bash "$KEEL/bin/keel" fanout P1            # workers in parallel + reduction
bash "$KEEL/bin/keel" fanout P1 --prompt   # only the prompts, one manual session per task
bash "$KEEL/bin/keel" fanout P1 --reduce   # reduction only, after sessions run by hand
```

In Claude Code or Antigravity without a CLI: launch one subagent per prompt in `logs/agent/fanout_P1_task<n>.prompt.md`
(all at once), then run `--reduce`. Workers never touch `PLAN.md` or `PROGRESS.md`.

After `FANOUT: PASS` the main session runs each task's verification, marks ✅ and
appends the `PROGRESS.md` entry. After `FANOUT: FAIL` convergence does not start.
