// Exercise OMP's native extension callbacks without OMP, credentials or network.
import assert from "node:assert/strict";
import { mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import register from "../adapters/omp/keel.mjs";

const manifest = JSON.parse(readFileSync(new URL("../package.json", import.meta.url)));
assert.deepEqual(manifest.omp.extensions, ["./adapters/omp/keel.mjs"]);
assert.deepEqual(manifest.omp.skills, ["./skills"]);
const handlers = {};
register({ on(name, fn) { handlers[name] = fn; } });
const root = mkdtempSync(join(tmpdir(), "keel omp "));
const sub = join(root, "sub");
const ctx = { cwd: sub };
const start = () => handlers.before_agent_start({ reason: "prompt", systemPrompt: ["original"] }, ctx);
const tool = (toolName, input) => handlers.tool_call({ toolName, input }, ctx);
const write = path => tool("write", { path });

try {
  mkdirSync(sub);
  mkdirSync(join(root, ".git"));
  assert.equal(start(), undefined);
  assert.equal(write("a"), undefined);
  mkdirSync(join(root, ".keel"));
  const prompt = start().systemPrompt;
  assert.equal(prompt[0], "original");
  assert.match(prompt.join("\n"), /PLANNING GATE/);
  assert.equal(start().systemPrompt.length, prompt.length);
  assert.equal(write("a").block, true);
  assert.equal(write("../PLAN.md"), undefined);
  assert.equal(write("PLAN.md").block, true);
  assert.equal(write("../logs/agent/out"), undefined);
  assert.equal(write("../logs/agent/../../code").block, true);
  writeFileSync(join(root, "PLAN.md"), "Plan status: DRAFT");
  assert.match(write("a").reason, /DRAFT/);
  assert.equal(tool("read", { path: "a" }), undefined);
  assert.equal(tool("edit", { path: "a" }).block, true);
  assert.equal(tool("edit", { input: "@@:open ../PLAN.md\n@@:find\nx\n@@:rep\ny" }), undefined);
  assert.equal(tool("edit", { input: "@@:open ../PLAN.md\n@@:open other file" }).block, true);
  assert.equal(tool("edit", { input: "unknown format" }).block, true);
  assert.equal(tool("ast_edit", { paths: ["../PLAN.md", "*.ts"] }).block, true);
  assert.equal(tool("ast_edit", {}).block, true);
  writeFileSync(join(root, "PLAN.md"), "Plan status: APPROVED");
  assert.equal(write("a"), undefined);
  assert.equal(tool("edit", { input: "@@:open a" }), undefined);
  writeFileSync(join(root, "AGENTS.md"), "PLANNING GATE");
  assert.match(start().systemPrompt.join("\n"), /already in context/);
  assert.doesNotMatch(start().systemPrompt.join("\n"), /PLANNING GATE/);
  mkdirSync(join(sub, ".git"));
  assert.equal(start(), undefined);
  assert.equal(write("a"), undefined);
} finally {
  rmSync(root, { recursive: true, force: true });
}
