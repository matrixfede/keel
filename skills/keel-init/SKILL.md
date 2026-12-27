---
name: keel-init
description: "Set up the current project for keel — .keel/ marker, logs/agent/, .gitignore entry and the pre-commit hook with its four deterministic checks. Use when the user asks to enable, install or initialise keel (or \"the plan gate\") in a project, or when the keel session banner says the project is not set up."
---

# /keel:init — arm keel in this project

Arguments: `[project_dir]`.

Run, from the project root (`KEEL` is the plugin folder two levels above this `SKILL.md`
— `${CLAUDE_PLUGIN_ROOT}` in Claude Code, `~/.gemini/config/plugins/keel` in Antigravity):

In Oh My Pi, set `KEEL` to the linked checkout before running the command
(default user link `$HOME/.omp/plugins/node_modules/keel-omp`). Pass the
intended project root explicitly, especially inside nested repositories.

```bash
KEEL="${KEEL:-${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/keel}}"
bash "$KEEL/bin/keel" init "$PWD"
```

It is idempotent. It creates in the project:

- `.keel/config` — marker: switches on the write-time gate and the session rules here
- `logs/agent/` and the `logs/` line in `.gitignore`
- `.git/hooks/pre-commit` with its own copy of `plan_graph.py` (survives without the plugin)

It does **not** create `PLAN.md`: that is written when a complex task arrives, from
`PLAN.template.md` at the plugin root. Last line on success: `KEEL: READY`.

Then tell the user, in plain words: what was created, that from now on complex tasks
start with a plan they must approve, and that `git commit --no-verify` bypasses the
hook when they know what they are doing. Commit `.keel/` and `.gitignore` if they want
collaborators' plugins to arm too.
