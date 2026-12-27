<p align="center">
  <img src="assets/hero.svg" alt="keel — the part of the boat you never see" width="100%">
</p>

**A plan-driven operating layer for coding agents — any agent, any model.**

[![tests](https://github.com/matrixfede/keel/actions/workflows/ci.yml/badge.svg)](https://github.com/matrixfede/keel/actions/workflows/ci.yml)
[![license: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![site](https://img.shields.io/badge/site-matrixfede.github.io%2Fkeel-2F6F8F)](https://matrixfede.github.io/keel/)

keel is a small set of markdown rules, templates and shell scripts you drop into
a repository so that a coding agent — Codex, Claude Code, Google Antigravity,
Gemini CLI, Cursor, GitHub Copilot, OpenCode, Aider, Pi or Oh My Pi (OMP) — works the same way on
every complex task: **plan first, get the plan approved, verify before closing,
keep an append-only record, and never grade its own work.**

No framework, no server, no SDK. Markdown, bash (3.2+, a stock Mac is fine),
python3 standard library, git.

<p align="center">
  <img src="assets/hook-demo.gif" alt="A commit closing a critical task is blocked until the checker's hash-sealed verdict exists; after the verdict it passes; after editing the file it is blocked again" width="100%">
</p>
<p align="center"><sub>The brake, not the engine: the pre-commit hook refuses to close a critical task without a hash-sealed verdict — and again the moment the reviewed file changes.</sub></p>

## Install

Two ways. **As a plugin** (Claude Code, Codex, Google Antigravity, [Oh My Pi](#oh-my-pi-omp)): installed
once, used in every project, nothing copied. **Copied into the project**: the
classic way, works with every agent, no plugin system needed. Both can coexist.

### As a plugin (Claude Code · Codex · Antigravity)

```bash
# Claude Code — inside a session
/plugin marketplace add matrixfede/keel
/plugin install keel@keel

# Codex — CLI or app
codex plugin marketplace add matrixfede/keel     # or a local clone: codex plugin marketplace add /path/to/keel
codex plugin add keel@keel

# Google Antigravity — CLI, IDE or 2.0 app
git clone https://github.com/matrixfede/keel.git ~/.gemini/config/plugins/keel
# (or from a local clone: agy plugin install /path/to/keel)

# then, in each project where keel should be armed
/keel:init                                       # or keel-init skill: .keel/ marker, logs/agent/, pre-commit hook
```

What the plugin does: at session start it injects `AGENTS.md` (only in projects
that have `.keel/`, a `PLAN.md`, or keel's `AGENTS.md`; elsewhere a one-line hint),
a `PreToolUse` hook enforces the planning gate at write time (`Write`/`Edit` in
Claude Code, `apply_patch` in Codex, `write_file`/`edit_file` in Antigravity), and
six skills wrap the scripts: `keel-init`, `keel-status`, `keel-check`,
`keel-premortem`, `keel-fanout`, plus `keel` (the rules). Claude Code and
Antigravity also get two subagents, `checker` and `arguer`, for the fresh-context
roles without a second CLI. The scripts run from the plugin folder against the
current project:

```bash
KEEL="${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/keel}"
bash "$KEEL/bin/keel" verify|graph|check|premortem|fanout|health|init|hook
```

The pre-commit hook installed by `/keel:init` carries its own copy of
`plan_graph.py`, so a collaborator without the plugin — or CI — is held to the
same four checks. To try a local clone without installing: `claude --plugin-dir /path/to/keel`.

### Oh My Pi (OMP)

Link a stable checkout once. OMP runs the extension with its built-in runtime.

```bash
git clone https://github.com/matrixfede/keel.git "$HOME/.local/share/keel/omp"
omp plugin link "$HOME/.local/share/keel/omp"
omp plugin list
```

From the root of the project where you want Keel, run the following.
Passing the directory explicitly keeps nested repositories separate. Initialization
installs a Git pre-commit hook in that project. Check for an existing hook first.

```bash
KEEL="$HOME/.local/share/keel/omp"
bash "$KEEL/bin/keel" init "$PWD"
AGENT_BACKEND=omp omp
```

New OMP sessions expose the six Keel skills. In a Keel project the extension
supplies the rules before the first request and checks native `write`,
`edit` and `ast_edit` calls against the plan. It does not intercept shell
commands. You can also use `AGENT_BACKEND=omp` with `bin/keel` without
installing the extension. See [permissions and examples](adapters/README.md#oh-my-pi-omp).

### Copied into the project (any agent)

```bash
git clone https://github.com/matrixfede/keel.git /tmp/keel
cd /path/to/your/project
cp -r /tmp/keel/{AGENTS.md,prompts,adapters,scripts,PLAN.template.md,PROGRESS.template.md} .
mkdir -p docs && cp -R /tmp/keel/docs/AGENT_SOP.md /tmp/keel/docs/quality docs/
chmod +x scripts/*.sh scripts/hooks/*.sh adapters/*.sh
mkdir -p logs/agent && echo "logs/" >> .gitignore
bash scripts/install_git_hook.sh                 # pre-commit hook, 4 deterministic checks
bash adapters/install_adapter.sh claude          # only for Claude Code, Gemini CLI or Aider (claude|gemini|aider|all)
git add -A && git commit -m "chore: add keel"
```

Codex, Cursor, Copilot, OpenCode, Pi and OMP read `AGENTS.md` natively. Claude Code,
Gemini CLI and Aider get a one-line bridge file from `adapters/install_adapter.sh`.
If the project already has an `AGENTS.md`, append keel's to it instead of
overwriting.

## How it works

<p align="center">
  <img src="assets/how-it-works.svg" alt="Flow: describe a problem → classify → PLAN.md (DRAFT) → human go → APPROVED → task → verify → done, with the fail loop and the PROGRESS.md entry" width="100%">
</p>

1. **You describe a problem**, not a command.
2. **The agent writes `PLAN.md` and stops.** Objective, dated requirements, a
   task table with a verification per row, output contracts, the plan graph
   validated (`GRAPH: OK`), and — for critical or hard-to-undo work — a
   pre-mortem run from a fresh context. It ends with
   `Plan awaiting approval. Reply "go" to proceed, or state your corrections.`
3. **You reply `go`**, or correct the plan; it stays `DRAFT` until you do.
4. **The agent works task by task.** `🔄` → verification runs → `✅` only on
   PASS. Every checkpoint appends an entry to `PROGRESS.md`. Every action is
   explained in plain words — what, why, effect — in the language you write in.

To skip the gate once, say so explicitly: "skip the plan".

## Adaptive quality profiles

Use the output name to select relevant [profiles](docs/quality) before work.
Add a domain explicitly when the filename is ambiguous. For example:

```bash
bash bin/keel quality out/brief.pdf --profile research
bash bin/keel quality --profile backend --profile infrastructure
```

Open the final export in a suitable viewer. Only after successful inspection,
record the actual observations and verify the same bytes. Example for a
two-page brief (replace the sample observations with your own):

```bash
bash bin/keel quality --record out/brief.pdf \
  --integrity "Opened in Preview, totals match the source table" \
  --visual "Both pages at 100%, table fits, no clipping" \
  --accessibility "Headings and reading order checked, chart has text equivalent" \
  --privacy "Checked metadata and annotations, no internal notes"
bash bin/keel verify quality out/brief.pdf
```

The check validates file structure where supported and a matching inspection
record. Rendering, accessibility and correctness require real review.
For copy-in use `python3 scripts/quality.py` and `bash scripts/verify.sh`.
See [SOP-11](docs/AGENT_SOP.md#sop-11--adaptive-quality-checks) for scope,
automatic selection and failure behavior.

## Desktop apps too, not only the terminal

keel is files in a folder, so it works wherever an agent works in that folder:
the Codex app, Cursor, Windsurf, VS Code with Claude Code or Copilot, Claude
Desktop (Cowork) with the project folder connected, or a plain chat with the
folder attached. The rules load natively where the app reads `AGENTS.md` /
`CLAUDE.md`; where it does not, one first message does it — "Read `AGENTS.md`
and `docs/AGENT_SOP.md`, then: *<your problem>*". The plan, the log and the
approval are the same files; the pre-commit hook fires whenever anyone — app or
human — commits.

<p align="center">
  <img src="assets/desktop-demo.gif" alt="In a desktop agent app with the project folder connected: the user describes a problem, the agent writes PLAN.md as DRAFT and waits, the user replies go, the plan becomes APPROVED, PROGRESS.md appears, task 1 runs its verification and closes" width="100%">
</p>
<p align="center"><sub>Schematic of the flow in any desktop agent app: the plan is a file in the folder, the approval is a word in the chat, the verification is a command whose last line says PASS.</sub></p>

## What's in the box

| | |
|---|---|
| `AGENTS.md` | The rules: planning gate, status marking, verification gate, communication style, working method. Standard `agents.md` file. |
| `docs/AGENT_SOP.md` | Operating procedures SOP-0 … SOP-11. |
| `PLAN.template.md` · `PROGRESS.template.md` | Working memory (state) and progress log (append-only history). |
| `scripts/verify.sh` | Validation gate for code and inspected files → `VERIFY: PASS\|FAIL`. |
| `scripts/plan_graph.py` | Reads the plan table as a graph: cycles, fake independence, missing verification or contract, execution waves → `GRAPH: OK\|FAIL`. |
| `scripts/checker.sh` | Fresh-context hostile review of critical tasks; verdict file with the artifact's SHA-256 → `CHECKER: KEEP\|DROP`. |
| `scripts/premortem.sh` | Plan pre-mortem from a fresh context → `PREMORTEM: DONE`. |
| `scripts/fanout.sh` | One session per task of a parallel group, then a model-free reduction → `FANOUT: PASS\|FAIL`. |
| `scripts/lib_agent.sh` | The only place an agent CLI is invoked: `codex`, `claude`, `agy`, `gemini`, `opencode`, `copilot`, `omp`, `custom`. |
| `scripts/install_git_hook.sh` | Pre-commit hook: no code while `DRAFT`; no critical `✅` without a valid verdict; no broken graph; no line removed from `PROGRESS.md`. |
| `scripts/hooks/keel_gate.sh` | The gate enforced at write time via `PreToolUse` (Claude Code, Codex, Antigravity); silent in projects that do not use keel. |
| `bin/keel` · `scripts/init_project.sh` | One entry point for the scripts wherever the pack lives; `keel init` arms a project (marker, logs, pre-commit hook). |
| `hooks.json` · `hooks/` · `skills/` · `agents/` | The plugin surface: session-start rules + write-time gate, six skills, two subagents (`checker`, `arguer`). Manifests in `plugin.json`, `.claude-plugin/`, `.codex-plugin/`. |
| `prompts/` | Role prompts — research, data, code, arguer (pre-mortem), checker (+ JSON schema). |
| `adapters/` | Bridge files and the agent compatibility matrix. |
| `tests/run_tests.sh` | End-to-end and quality checks; no agent CLI or network needed. |

## What keel puts under each gear

Every framework ships the three gears — an agent that gets the end state, a
loop that iterates against a check, a graph that runs work in parallel. keel
does not compete on them. It adds the parts none of them ship, and each one is
a brake, not a throttle: **the gate**, **the append-only log**, **the arguer**,
**the fake edge test**, **output contracts**, **the model-free reduction**,
**the hash-sealed verdict**.

**Under the agent.** `PLAN.md` says where the work is; `PROGRESS.md` says how it got
there, one DID / DECIDED / BLOCKED / NEXT entry per checkpoint, never
rewritten. Before approval, `premortem.sh` asks a fresh session not "is the plan
good?" but "it failed — why?", and the top three answers enter the plan with a
countermeasure each.

**Under the loop.** One-off or subjective work gets user review. Repeatable,
independently measurable work without mid-task human input uses a rubric of 3–5 measurable criteria approved with the plan. Each pass logs a
row — weakest criterion, score, what changed, new score. A score that drops
stops the loop; a criterion that stays weakest three times is reworded through
the gate. Two stop conditions, always: success or ceiling.

**Under the graph.** "Depends on" holds real dependencies only; `plan_graph.py` proves
it and prints the execution waves. Tasks in a parallel group declare an output
contract — file, shape, a runnable check — so the next node can consume the
result with nobody in between. `fanout.sh` runs a group in parallel and
reduces without a model. Critical tasks pass through `checker.sh`: a new
session in a folder holding only a copy of the artifact, three independent
checks, at least two out of three, a separate quality veto, verdict computed by the script and sealed
with the artifact's hash so it expires if the file changes.

## keel is not an orchestrator

Orchestrators make agents go: they execute the graph, retry, fan out, scale.
keel makes them accountable: the graph lives in a plan a person approves, and
the rules are enforced by git, not by the model's good will. Use both — keel
sits above whatever runs the work.

| | Where the graph lives | Who approves before code is written | What is enforced — and by what | Vendor |
|---|---|---|---|---|
| **Orchestration frameworks** (LangGraph, CrewAI, AutoGen) | Python code, written by a developer | Optional human-in-the-loop node, if you build one | Nothing beyond your own code | Any model, your stack |
| **Agent-native subagents** (Claude Code, Codex, Copilot) | Implicit in the conversation | Per-tool permission prompts; PR review afterwards | Vendor hooks or sandbox, one agent only | One vendor |
| **A bare `AGENTS.md`** | Nowhere | Whatever the text says | Nothing — instructions the model may skip | Any |
| **keel** | `PLAN.md`, a table a person reads, validated by `plan_graph.py` | Explicit `DRAFT → APPROVED` state before any write | Git pre-commit hook (4 checks) · hash-sealed checker verdict · write-time hook where the agent allows it | Any agent, any model |

What keel does **not** do: run your graph at scale, manage distributed state,
retries or queues, replace CI, or remove the human. It is the keel, not the engine.

## Compatibility

Everything binding is markdown, standard python3 and git — identical for every
agent. What varies is isolated in two places: how an agent reads `AGENTS.md`
(`adapters/`) and how a fresh session is opened (`scripts/lib_agent.sh`).

| Agent | `AGENTS.md` | Fresh sessions |
|---|---|---|
| Oh My Pi (OMP) | native or plugin with write checks | `omp -p --no-session`, tool allowlist and strict JSON schema |
| Google Antigravity (CLI `agy`, IDE, 2.0 app) | native · or plugin (rules + write-time hook) | `agy -p`, `--sandbox`, `--json-schema`, or `checker` / `arguer` subagents |
| Codex app · Cursor · Windsurf · VS Code (Claude Code, Copilot) | native | as their CLIs, or `--prompt` / `--record` by hand |
| Claude Desktop (Cowork), chat apps with a folder attached | first message: "Read `AGENTS.md`…" | `--prompt` / `--record` by hand |
| OpenAI Codex | native · or plugin (rules + write-time hook) | `codex exec`, OS sandbox, JSON schema |
| Claude Code | plugin (rules + write-time hook) · or `CLAUDE.md` bridge | `claude -p --restricted`, or the `checker` subagent |
| Gemini CLI | `.gemini/settings.json` bridge | `gemini -p --approval-mode plan\|yolo` |
| Cursor · GitHub Copilot · OpenCode · Pi | native | `copilot -p`, `opencode run`, or `custom` |
| Aider | `.aider.conf.yml` bridge | `custom` |

Without any CLI, `checker.sh`, `premortem.sh` and `fanout.sh` write the prompt
for a session you open by hand — any agent, even a web chat — and record the
outcome with `--record` / `--reduce`. Details in [`adapters/README.md`](adapters/README.md).

## API use

Concatenate `AGENTS.md`, `docs/AGENT_SOP.md` and, optionally, a role prompt
into the system-instructions field of any provider. `prompts/checker.schema.json`
is a JSON schema for structured checker responses.

## Tests

```bash
bash tests/run_tests.sh        # offline checks · fake agent backends · Ubuntu and macOS (bash 3.2) in CI
```

## License

[MIT](LICENSE) © 2026 Federico Gabrielli
