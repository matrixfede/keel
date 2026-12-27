// OMP supplies the JS runtime. Keel's shared hooks own the plan policy.
import { spawnSync } from "node:child_process";
import { existsSync, readFileSync } from "node:fs";
import { dirname, join, relative, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const home = fileURLToPath(new URL("../../", import.meta.url));

function project(cwd) {
  for (let dir = resolve(cwd); ; dir = dirname(dir)) {
    if (existsSync(join(dir, "PLAN.md")) || existsSync(join(dir, ".keel"))) return dir;
    const rules = join(dir, "AGENTS.md");
    if (existsSync(rules) && readFileSync(rules, "utf8").includes("PLANNING GATE")) return dir;
    if (existsSync(join(dir, ".git")) || dirname(dir) === dir) return;
  }
}

function hook(root, script, payload) {
  return spawnSync("bash", [join(home, "scripts/hooks", script)], {
    cwd: root, env: { ...process.env, KEEL_PROJECT: root },
    input: JSON.stringify({ cwd: root, ...payload }), encoding: "utf8", timeout: 10000,
  });
}

function targets(tool, input) {
  if (tool === "ast_edit") return input.paths;
  if (tool === "edit" && typeof input.input === "string") {
    // One edit script can open several files. Escaped literal headers are text.
    return Array.from(input.input.matchAll(/^@@:open[ \t]+(.+)$/gm), m => m[1].trim());
  }
  return [input.path];
}

export default function keel(omp) {
  omp.on("before_agent_start", (event, ctx) => {
    const root = project(ctx.cwd);
    if (!root || event.reason === "revive") return;
    const result = hook(root, "session_start.sh", {});
    if (result.status !== 0) throw result.error || new Error(result.stderr || "Keel startup failed");
    const header = "Oh My Pi: use the keel home below as KEEL. Prefix Keel review and worker commands with AGENT_BACKEND=omp.";
    return { systemPrompt: [...event.systemPrompt, header, result.stdout] };
  });

  omp.on("tool_call", (event, ctx) => {
    if (!["write", "edit", "ast_edit"].includes(event.toolName)) return;
    const root = project(ctx.cwd);
    if (!root) return;
    const files = targets(event.toolName, event.input);
    // Unknown paths and unscoped rewrites are ordinary writes, never plan exceptions.
    const paths = Array.isArray(files) && files.length ? files : [null];
    const names = paths.map(file => {
      if (typeof file !== "string" || !file || /[\r\n\t]/.test(file)) return "(unresolved write)";
      return relative(root, resolve(ctx.cwd, file)) || "(project root)";
    });
    const result = hook(root, "keel_gate.sh", {
      tool_name: "omp:" + event.toolName, tool_input: { paths: names },
    });
    if (result.status !== 0) {
      return { block: true, reason: result.stderr?.trim() || "Keel could not verify plan approval" };
    }
  });
}
