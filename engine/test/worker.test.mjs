// Run: node --test engine/test/   (Node 22). Mocks GitHub; never calls the network.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync, writeFileSync, mkdtempSync } from "node:fs";
import { execFileSync } from "node:child_process";
import { tmpdir } from "node:os";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const dir = mkdtempSync(join(tmpdir(), "engine-"));
const src = readFileSync(join(here, "..", "worker.js"), "utf8").replace('import PAGE from "./page.html";', 'const PAGE = "<p>page</p>";');
writeFileSync(join(dir, "worker.mjs"), src);
const W = await import(join(dir, "worker.mjs"));
const worker = W.default;

const env = { GITHUB_TOKEN: "ghs_test", ENGINE_ACCESS_KEY: "open-sesame", REPO: "arm-pz/caffeinity-skills", WORKFLOW: "skill-pilot.yml", REF: "main", DAILY_CAP: "2" };
const auth = { authorization: "Bearer open-sesame" };

function artifactZip() {
  const out = join(dir, "art.zip");
  execFileSync("python3", ["-I", "-c", `
import zipfile, json, io, sys
inner = io.BytesIO()
with zipfile.ZipFile(inner, "w") as z: z.writestr("demo-skill/SKILL.md", "---\\nname: demo-skill\\n---\\n")
with zipfile.ZipFile(sys.argv[1], "w") as z:
    z.writestr("report.json", json.dumps({"status": "ready", "headline": "demo-skill is ready to inspect", "checks": [{"check": "Size", "ok": True, "detail": "1 file"}], "result": {"skill_name": "demo-skill"}}), compress_type=zipfile.ZIP_DEFLATED)
    z.writestr("report.md", "## demo", compress_type=zipfile.ZIP_STORED)
    z.writestr("demo-skill.zip", inner.getvalue(), compress_type=zipfile.ZIP_STORED)
`, out]);
  return new Uint8Array(readFileSync(out));
}

function mockGitHub({ runsToday = 0, run = null, jobs = [] } = {}) {
  const calls = [];
  const zip = artifactZip();
  globalThis.fetch = async (url, init = {}) => {
    calls.push({ url: String(url), init });
    const u = String(url);
    if (u.startsWith("https://storage.example/")) {
      assert.equal(init.headers, undefined, "the token must not go to the storage redirect");
      return new Response(zip);
    }
    assert.match(init.headers.authorization, /^Bearer ghs_test$/);
    if (u.includes("/dispatches")) return new Response(null, { status: 204 });
    if (u.includes("/runs?event=workflow_dispatch&created")) return Response.json({ total_count: runsToday });
    if (u.includes("/runs?event=workflow_dispatch&per_page")) return Response.json({ workflow_runs: run ? [run] : [] });
    if (u.endsWith("/jobs")) return Response.json({ jobs });
    if (u.endsWith("/artifacts")) return Response.json({ artifacts: [{ id: 7, name: `skill-pilot-${run.id}`, expired: false }] });
    if (u.endsWith("/artifacts/7/zip")) return new Response(null, { status: 302, headers: { location: "https://storage.example/a.zip" } });
    return new Response("nope", { status: 404 });
  };
  return calls;
}

const req = (path, init = {}) => new Request("https://engine.example" + path, init);

test("serves the page without signing in, with a strict CSP", async () => {
  const r = await worker.fetch(req("/"), env);
  assert.equal(r.status, 200);
  assert.match(r.headers.get("content-security-policy"), /connect-src 'self'/);
});

test("refuses the API without the right key", async () => {
  mockGitHub();
  assert.equal((await worker.fetch(req("/api/check"), env)).status, 401);
  assert.equal((await worker.fetch(req("/api/check", { headers: { authorization: "Bearer nope" } }), env)).status, 401);
  assert.equal((await worker.fetch(req("/api/check", { headers: auth }), env)).status, 200);
});

test("says it is not set up when secrets are missing", async () => {
  const r = await worker.fetch(req("/api/check", { headers: auth }), { ...env, GITHUB_TOKEN: "" });
  assert.equal(r.status, 503);
});

test("starts a run with the n8n contract inputs", async () => {
  const calls = mockGitHub();
  const r = await worker.fetch(req("/api/run", { method: "POST", headers: auth, body: JSON.stringify({ source_text: "1. Do this\n2. Then that" }) }), env);
  assert.equal(r.status, 202);
  const { id } = await r.json();
  const d = calls.find(c => c.url.endsWith("/actions/workflows/skill-pilot.yml/dispatches"));
  const body = JSON.parse(d.init.body);
  assert.equal(body.ref, "main");
  assert.deepEqual(Object.keys(body.inputs).sort(), ["request_id", "source_text", "source_url"]);
  assert.equal(body.inputs.request_id, id);
});

test("moves a lone link from the text box to the link field, drops non-web links", () => {
  assert.deepEqual(W.cleanRequest({ source_text: "https://x.com/a/status/1" }), { url: "https://x.com/a/status/1", text: "" });
  assert.deepEqual(W.cleanRequest({ source_url: "javascript:alert(1)", source_text: "hi" }), { url: "", text: "hi" });
});

test("rejects an empty post and stops at the daily cap", async () => {
  mockGitHub();
  assert.equal((await worker.fetch(req("/api/run", { method: "POST", headers: auth, body: "{}" }), env)).status, 400);
  mockGitHub({ runsToday: 2 });
  assert.equal((await worker.fetch(req("/api/run", { method: "POST", headers: auth, body: JSON.stringify({ source_text: "x" }) }), env)).status, 429);
});

test("maps live steps to plain stages", () => {
  const running = { status: "in_progress" };
  assert.equal(W.stageOf(null).stage, 1);
  assert.equal(W.stageOf(running, [{ name: "Run Workflow 1 unattended", status: "in_progress" }]).stage, 2);
  assert.equal(W.stageOf(running, [{ name: "Check, zip and write the report", status: "in_progress" }]).stage, 3);
  assert.equal(W.stageOf(running, [{ name: "Upload the skill and report", status: "in_progress" }]).stage, 4);
  assert.equal(W.stageOf({ status: "completed", conclusion: "success" }).stage, 5);
  assert.equal(W.stageOf({ status: "completed", conclusion: "failure" }).stage, -1);
});

test("a finished run returns the report and the skill zip, never the token", async () => {
  const run = { id: 99, status: "completed", conclusion: "success", display_title: "skill-request abc12345", html_url: "https://github.com/x/runs/99" };
  mockGitHub({ run });
  const s = await (await worker.fetch(req("/api/run/abc12345", { headers: auth }), env)).json();
  assert.equal(s.stage, 5);
  assert.equal(s.report.result.skill_name, "demo-skill");
  assert.equal(s.zip, true);
  assert.doesNotMatch(JSON.stringify(s), /ghs_test/);
  const z = await worker.fetch(req("/api/run/abc12345/zip", { headers: auth }), env);
  assert.equal(z.status, 200);
  assert.match(z.headers.get("content-disposition"), /demo-skill\.zip/);
  const files = await W.readZip(new Uint8Array(await z.arrayBuffer()));
  assert.ok(files["demo-skill/SKILL.md"]);
});
