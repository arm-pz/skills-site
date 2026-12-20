// Skillsmith engine: a small Cloudflare Worker that lets a signed-in visitor start Workflow 1
// (the "Skill pilot" GitHub Action in caffeinity-skills) and follow it to the finished skill.
// The GitHub token lives only here, as a Worker secret. The browser never sees it.
//
// Secrets (wrangler secret put):  GITHUB_TOKEN, ENGINE_ACCESS_KEY
// Vars (wrangler.toml):           REPO, WORKFLOW, REF, DAILY_CAP
import PAGE from "./page.html";

const GH = "https://api.github.com";
const MAX_TEXT = 20000;

export default {
  async fetch(req, env) {
    const url = new URL(req.url);
    try {
      if (url.pathname === "/" && req.method === "GET") {
        return new Response(PAGE, { headers: pageHeaders() });
      }
      if (!url.pathname.startsWith("/api/")) return json({ error: "not found" }, 404);
      if (!env.GITHUB_TOKEN || !env.ENGINE_ACCESS_KEY) return json({ error: "The engine is not set up yet." }, 503);
      if (!(await signedIn(req, env))) return json({ error: "Wrong or missing access key." }, 401);

      if (url.pathname === "/api/check" && req.method === "GET") return json({ ok: true });
      if (url.pathname === "/api/run" && req.method === "POST") return startRun(req, env);
      const m = url.pathname.match(/^\/api\/run\/([a-z0-9-]{8,40})(\/zip)?$/);
      if (m && req.method === "GET") return m[2] ? skillZip(m[1], env) : runStatus(m[1], env);
      return json({ error: "not found" }, 404);
    } catch (e) {
      return json({ error: "Something went wrong on our side.", detail: String(e && e.message || e).slice(0, 200) }, 500);
    }
  },
};

export function pageHeaders() {
  return {
    "content-type": "text/html; charset=utf-8",
    "content-security-policy": "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src https://fonts.gstatic.com; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'",
    "referrer-policy": "no-referrer",
    "x-content-type-options": "nosniff",
  };
}

function json(obj, status = 200) {
  return new Response(JSON.stringify(obj), { status, headers: { "content-type": "application/json", "cache-control": "no-store" } });
}

async function signedIn(req, env) {
  const got = (req.headers.get("authorization") || "").replace(/^Bearer\s+/i, "");
  if (!got) return false;
  const enc = new TextEncoder();
  const [a, b] = await Promise.all([got, env.ENGINE_ACCESS_KEY].map(s => crypto.subtle.digest("SHA-256", enc.encode(s))));
  const x = new Uint8Array(a), y = new Uint8Array(b);
  let diff = 0;
  for (let i = 0; i < x.length; i++) diff |= x[i] ^ y[i];
  return diff === 0;
}

function gh(env, path, init = {}) {
  return fetch(GH + path, {
    ...init,
    headers: {
      authorization: `Bearer ${env.GITHUB_TOKEN}`,
      accept: "application/vnd.github+json",
      "x-github-api-version": "2022-11-28",
      "user-agent": "skillsmith-engine",
      ...(init.headers || {}),
    },
  });
}

export function cleanRequest(body) {
  let url = String(body.source_url || "").trim();
  let text = String(body.source_text || "").trim();
  if (url && !/^https?:\/\/[^\s]+$/i.test(url)) url = "";
  if (!url && /^https?:\/\/\S+$/i.test(text)) { url = text; text = ""; }
  if (text.length > MAX_TEXT) text = text.slice(0, MAX_TEXT);
  return { url, text };
}

async function startRun(req, env) {
  let body;
  try { body = await req.json(); } catch { return json({ error: "Send the post as JSON." }, 400); }
  const { url, text } = cleanRequest(body);
  if (!url && !text) return json({ error: "Paste a post's link or its text." }, 400);

  const cap = Number(env.DAILY_CAP || 20);
  const today = new Date().toISOString().slice(0, 10);
  const runs = await gh(env, `/repos/${env.REPO}/actions/workflows/${env.WORKFLOW}/runs?event=workflow_dispatch&created=>=${today}&per_page=1`);
  if (runs.ok && (await runs.json()).total_count >= cap) return json({ error: "Today's runs are used up. Try again tomorrow." }, 429);

  const id = crypto.randomUUID().slice(0, 18);
  const r = await gh(env, `/repos/${env.REPO}/actions/workflows/${env.WORKFLOW}/dispatches`, {
    method: "POST",
    body: JSON.stringify({ ref: env.REF || "main", inputs: { source_url: url, source_text: text, request_id: id } }),
  });
  if (r.status !== 204) return json({ error: "The forge didn't start.", detail: `GitHub said ${r.status}` }, 502);
  return json({ id }, 202);
}

async function findRun(id, env) {
  const r = await gh(env, `/repos/${env.REPO}/actions/workflows/${env.WORKFLOW}/runs?event=workflow_dispatch&per_page=30`);
  if (!r.ok) throw new Error(`runs ${r.status}`);
  const { workflow_runs = [] } = await r.json();
  return workflow_runs.find(w => w.display_title === `skill-request ${id}`) || null;
}

// Map the Action's steps to the stages on the page, in plain words.
export function stageOf(run, steps) {
  if (!run) return { stage: 1, now: "Waiting for a free machine to start on your post." };
  if (run.status === "completed") {
    return run.conclusion === "success"
      ? { stage: 5, now: "Done." }
      : { stage: -1, now: "The run stopped before it finished." };
  }
  const live = (steps || []).find(s => s.status === "in_progress");
  const name = live ? live.name : "";
  if (/Run Workflow 1/.test(name)) return { stage: 2, now: "Shaping the skill and testing it as it goes. This is the longest part, about five minutes." };
  if (/Check, zip/.test(name)) return { stage: 3, now: "Running the checks and writing the test report." };
  if (/Upload/.test(name)) return { stage: 4, now: "Packing the files." };
  return { stage: 1, now: "Reading your post." };
}

async function runStatus(id, env) {
  const run = await findRun(id, env);
  let steps = [];
  if (run && run.status !== "completed") {
    const j = await gh(env, `/repos/${env.REPO}/actions/runs/${run.id}/jobs`);
    if (j.ok) {
      const { jobs = [] } = await j.json();
      const draft = jobs.find(x => x.name === "draft");
      if (draft) steps = draft.steps || [];
      if (!draft && jobs.some(x => x.name === "gate" && x.status !== "completed")) steps = [];
    }
  }
  const s = stageOf(run, steps);
  const out = { id, ...s, started: run ? run.run_started_at : null, log: run ? run.html_url : null };
  if (run && run.status === "completed" && run.conclusion === "success") {
    const files = await artifactFiles(run.id, env);
    if (files) {
      const rep = files["report.json"];
      if (rep) out.report = JSON.parse(new TextDecoder().decode(rep));
      out.zip = Object.keys(files).some(n => /^[a-z0-9-]+\.zip$/.test(n));
    }
  }
  return json(out);
}

async function skillZip(id, env) {
  const run = await findRun(id, env);
  if (!run || run.conclusion !== "success") return json({ error: "Not ready yet." }, 404);
  const files = await artifactFiles(run.id, env);
  const name = files && Object.keys(files).find(n => /^[a-z0-9-]+\.zip$/.test(n));
  if (!name) return json({ error: "This run made no skill." }, 404);
  return new Response(files[name], {
    headers: { "content-type": "application/zip", "content-disposition": `attachment; filename="${name}"`, "cache-control": "no-store" },
  });
}

async function artifactFiles(runId, env) {
  const a = await gh(env, `/repos/${env.REPO}/actions/runs/${runId}/artifacts`);
  if (!a.ok) return null;
  const { artifacts = [] } = await a.json();
  const art = artifacts.find(x => x.name === `skill-pilot-${runId}` && !x.expired);
  if (!art) return null;
  // GitHub answers with a redirect to short-lived storage; follow it without the token.
  const r = await gh(env, `/repos/${env.REPO}/actions/artifacts/${art.id}/zip`, { redirect: "manual" });
  const loc = r.headers.get("location");
  const z = loc ? await fetch(loc) : r;
  if (!z.ok) return null;
  return readZip(new Uint8Array(await z.arrayBuffer()));
}

// Minimal zip reader: enough for GitHub artifact archives (stored or deflated entries).
export async function readZip(buf) {
  const dv = new DataView(buf.buffer, buf.byteOffset, buf.byteLength);
  let eocd = -1;
  for (let i = buf.length - 22; i >= Math.max(0, buf.length - 65557); i--) {
    if (dv.getUint32(i, true) === 0x06054b50) { eocd = i; break; }
  }
  if (eocd < 0) throw new Error("not a zip");
  const count = dv.getUint16(eocd + 10, true);
  let p = dv.getUint32(eocd + 16, true);
  const out = {};
  for (let n = 0; n < count; n++) {
    if (dv.getUint32(p, true) !== 0x02014b50) throw new Error("bad zip directory");
    const method = dv.getUint16(p + 10, true);
    const csize = dv.getUint32(p + 20, true);
    const nlen = dv.getUint16(p + 28, true), elen = dv.getUint16(p + 30, true), clen = dv.getUint16(p + 32, true);
    const local = dv.getUint32(p + 42, true);
    const name = new TextDecoder().decode(buf.subarray(p + 46, p + 46 + nlen));
    p += 46 + nlen + elen + clen;
    if (name.endsWith("/")) continue;
    const start = local + 30 + dv.getUint16(local + 26, true) + dv.getUint16(local + 28, true);
    const raw = buf.subarray(start, start + csize);
    if (method === 0) out[name] = raw.slice();
    else if (method === 8) out[name] = new Uint8Array(await new Response(new Blob([raw]).stream().pipeThrough(new DecompressionStream("deflate-raw"))).arrayBuffer());
  }
  return out;
}
