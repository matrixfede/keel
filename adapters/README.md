# adapters/ — getting every agent to read AGENTS.md

The pack has a single rules file, `AGENTS.md`, in the standard of the same
name (agents.md). Many agents read it on their own from the project root; for
the others, here are the small "bridge" files to copy into the project.

```bash
bash adapters/install_adapter.sh claude      # CLAUDE.md importing AGENTS.md + write-time hook
bash adapters/install_adapter.sh gemini      # .gemini/settings.json: reads AGENTS.md as a context file
bash adapters/install_adapter.sh aider       # .aider.conf.yml: read AGENTS.md + SOP
bash adapters/install_adapter.sh all         # all three
```

| Agent | Reads `AGENTS.md`? | What it needs | Fresh session (`lib_agent.sh`) |
|---|---|---|---|
| **Oh My Pi** (`omp`) | yes, native | optional [OMP plugin](#oh-my-pi-omp) for six skills and the write gate | `omp -p --no-session`, explicit tools, `--output-schema` |
| **Google Antigravity** (CLI `agy`, IDE, 2.0 app) | yes, native | nothing — or the keel plugin (`~/.gemini/config/plugins/keel`), which adds `hooks.json` write-time gate, 6 skills and `checker` / `arguer` subagents | `agy -p --mode plan --sandbox` / `--json-schema`, or subagents |
| **OpenAI Codex** (CLI/IDE) | yes, native | nothing — or the keel plugin, which also adds the write-time gate | `codex exec` — OS sandbox, JSON schema |
| **Claude Code** | no (reads `CLAUDE.md`) | the keel plugin (rules injected at session start), or `adapters/claude/CLAUDE.md` (`@AGENTS.md`) | `claude -p --restricted` / `acceptEdits`, or the plugin's `checker` subagent + `checker.sh --from` |
| **Gemini CLI** | no (reads `GEMINI.md`) | `adapters/gemini/.gemini/settings.json` → `context.fileName: ["AGENTS.md","GEMINI.md"]` | `gemini -p --approval-mode plan\|yolo` |
| **Cursor** (IDE and `cursor-agent`) | yes, native | nothing (`.cursor/rules` optional) | `custom` backend |
| **GitHub Copilot** (CLI, coding agent) | yes, native | nothing | `copilot -p --allow-all-tools` |
| **OpenCode** | yes, native | nothing | `opencode run --agent plan` / `--auto` |
| **Aider** | no | `adapters/aider/.aider.conf.yml` (`read:`) | `custom` backend (`aider --message`) |
| **Pi coding agent** | yes (AGENTS.md in cwd) | nothing | `custom` backend |
| **Windsurf / Cline / Roo / Amp / Jules** | mostly yes | if not: copy a `CLAUDE.md`-style file under the name the agent expects | `custom` backend or by hand |
| **Desktop apps** — Codex app, Cursor, Windsurf, VS Code extensions | as their CLI/agent | nothing | as their CLI, or `--prompt` / `--record` by hand |
| **Claude Desktop (Cowork)**, chat apps with a folder attached | no | first message: "Read `AGENTS.md` and `docs/AGENT_SOP.md`, then: …" | `--prompt` / `--record` by hand (the app's shell can run the scripts) |

CLIs whose non-interactive invocation was verified (real flags, not inferred):
codex-cli 0.153, claude-code 2.1, agy 1.5, gemini-cli 0.58, opencode 1.18,
copilot-cli 1.0, omp 19.8.14. For the others use `AGENT_BACKEND=custom` with two commands:

```bash
# example: pi coding agent
export AGENT_BACKEND=custom
export AGENT_CMD_READONLY='cd "$WORKDIR" && pi -p "$(cat "$PROMPT_FILE")" > "$OUT_FILE"'
export AGENT_CMD_WRITE='cd "$WORKDIR" && pi -p "$(cat "$PROMPT_FILE")" > "$OUT_FILE"'
# example: aider (write only; for the read-only checker use --prompt and --record)
export AGENT_CMD_WRITE='cd "$WORKDIR" && aider --yes-always --no-git --message "$(cat "$PROMPT_FILE")" > "$OUT_FILE"'
```

## Oh My Pi (OMP)

Use [the plugin setup](../README.md#oh-my-pi-omp) or copy the pack into a
project that already uses OMP. The native extension is optional for headless
runs. OMP comes last in auto-detection to preserve existing backend choices.

```bash
KEEL="$HOME/.local/share/keel/omp"
bash "$KEEL/bin/keel" quality out/brief.pdf --profile research
AGENT_BACKEND=omp bash "$KEEL/bin/keel" premortem
AGENT_BACKEND=omp bash "$KEEL/bin/keel" check 4 out/brief.pdf
AGENT_BACKEND=omp bash "$KEEL/bin/keel" fanout P1
```

If you previously linked individual Keel skills into `~/.omp/agent/skills`,
back up those links outside the discovery directory to avoid duplicate entries.
Leave any customized checkout intact.

Use the actual task number, reviewed file and approved group. Set
`AGENT_MODEL` to choose a model, or leave it unset for OMP's configured
default. The checker requests a strict schema. A reviewer that cannot
inspect the delivered format must reject it. Use an independent reviewer
with a suitable viewer and `check --from` where necessary.

- Interactive sessions look up the nearest Keel marker, plan or copy-in
  rules, stopping at a Git boundary. OMP supplies context files natively.
  Keep context files enabled for copy-in projects.
- `before_agent_start` supplies the pack location and rules. `tool_call`
  forwards native writes, batched edits and AST rewrites to the shared gate.
  Commands in Bash, eval and external tools are outside this gate.
- Fresh sessions read the prompt on stdin with context, skills, rules and
  extensions disabled. The checker and pre-mortem get read, grep and glob.
  Structured output adds yield. Approved fan-out workers also get edit,
  write and bash. This tool list provides no OS sandbox. Run workers only
  in trusted workspaces or an isolated environment.
- Check installation with `omp plugin list`, `omp plugin doctor` and
  `omp render-system`. Keep the linked checkout in place and restart OMP
  after updates. To unlink, run `omp plugin uninstall keel-omp`.

## What does NOT depend on the agent (and therefore works everywhere)

- `PLAN.md`, `PROGRESS.md`, the table, the contracts, the rubrics: markdown.
- `plan_graph.py`: standard python3.
- The pre-commit hook: git. It is the same for every agent and is the only
  place where the rules are enforced in a way that cannot be bypassed,
  whichever model is working.
- `checker.sh`, `premortem.sh`, `fanout.sh` in `--prompt` / `--record` /
  `--reduce` mode: they work with any agent, even via a web chat, by pasting
  the prompt into a new session.

## What depends on the agent

- **The gate at write time** (not only at commit): Claude Code, Codex and Google
  Antigravity expose a `PreToolUse` hook that can block a write while the plan
  is DRAFT. One script serves all three, `scripts/hooks/keel_gate.sh`
  (`Write`/`Edit` paths in Claude Code, file names parsed from the `apply_patch`
  text in Codex, `write_file`/`edit_file` camelCase `toolCall` payloads in
  Antigravity). It is wired by the plugin (`hooks/hooks.json` for Claude/Codex,
  root `hooks.json` for Antigravity) or, copy-in, by
  `adapters/claude/claude-settings.json` → `.claude/settings.json`. OMP uses its own `tool_call` bridge to the same script. For the
  other agents the gate remains an instruction plus the pre-commit hook.
- **The sandbox of parallel sessions**: Codex (`workspace-write`) and Antigravity
  (`--sandbox` in read-only mode) provide built-in sandboxes; Claude Code, Gemini
  and Copilot work with auto-approved permissions, so fan-out there calls for
  more caution (or a container).
- **Schema-constrained output**: Codex and OMP (`--output-schema`) and Antigravity
  (`--json-schema`). For the others the prompt asks for JSON and `checker.sh`
  extracts it tolerantly; if it cannot, `CHECKER: ERROR` and no verdict — never a
  guessed KEEP.
