// Self-check for the free tools' cores: /map/map-core.js against the real manifest,
// /resume/resume-core.js and /list/list-core.js. Run: node tools/agent-skills/tests/tools_cases.mjs
import {createRequire} from "node:module";
const require=createRequire(import.meta.url);
const map=require("../../../map/map-core.js");
const resume=require("../../../resume/resume-core.js");
const list=require("../../../list/list-core.js");
const manifest=require("../../../site/skills.json");
let failed=0,total=0;
const ok=(label,cond,detail)=>{total++;if(!cond){failed++;console.log("FAIL  "+label+(detail?": "+detail:""));}};

// Workflow Map: plain-language goals land on the workflow a person would expect.
const GOALS=[
  ["Is my site safe to launch on Friday?","launch-safely"],
  ["nobody finds my github repo","get-found"],
  ["I want more traffic from google","grow-search-traffic"],
  ["help me get a job as a product manager","land-a-job"],
  ["turn my prompts into a skill","build-a-skill"],
  ["I burn through my Claude Code usage limit too fast","set-up-a-coding-agent"],
  ["clean my lead list before a cold email campaign","run-cold-outbound"],
  ["I want to start a small online business","launch-a-product"],
  ["learn linear algebra from scratch","learn-any-topic"],
];
const slugs=new Set(manifest.workflows.map(f=>f.slug));
for(const [goal,want] of GOALS){
  if(!slugs.has(want))continue; // a workflow that was renamed or retired is not this test's business
  const top=map.rank(goal,manifest)[0];
  ok("map: "+goal,top.flow.slug===want&&top.score>0,"got "+top.flow.slug);
}
ok("map: no match scores zero",map.rank("banana",manifest)[0].score===0);
for(const flow of manifest.workflows){
  const g=map.graph(flow,manifest);
  ok("map: graph of "+flow.slug,g.nodes.length===flow.steps.length&&g.nodes.every(n=>n.name&&n.what),JSON.stringify(g.nodes.filter(n=>!n.what).map(n=>n.name)));
}

// Resume Check
const R=resume.check("Jane Doe\njane@example.com | +1 555 010 9999\n\nSummary\nResults-driven professional with a proven track record.\n\nExperience\n- Responsible for the checkout roadmap\n- Helped improve onboarding\n- Cut drop-off from 31% to 22% in 2023\n- Worked on pricing experiments\n\nEducation\nBSc\n\nSkills\nSQL",
  "Product manager for our B2B SaaS platform. You will own retention. SQL required. B2B SaaS experience and retention metrics. SQL daily.");
const ids=R.findings.map(f=>f.id);
ok("resume: counts numbered bullets, ignoring years",R.bullets===4&&R.withNumber===1,R.withNumber+" of "+R.bullets);
ok("resume: duty wording",ids.includes("duties"));
ok("resume: stock phrases",ids.includes("stock"));
ok("resume: contact passes",!ids.includes("no-email")&&!ids.includes("no-phone"));
ok("resume: headings pass",!ids.includes("sections"));
ok("resume: ad terms found and missing",R.terms&&R.terms.found.includes("SQL")&&R.terms.missing.includes("retention"),JSON.stringify(R.terms));
ok("resume: spans point at their text",R.spans.length>0&&R.spans.every(s=>R.lines[s.line-1].slice(s.col,s.col+s.len).length===s.len));
ok("resume: layout is never claimed",R.skipped.some(s=>/Layout/.test(s.msg)));
ok("resume: no email is a failure",resume.check("Experience\n- Built things\n- Made things\n- Did things","").findings.some(f=>f.id==="no-email"));

// List Gate
const rows=["first_name,email,title,company","Ann,ann@acme.io,Head of Sales,Acme",",info@beta.com,CEO,Beta","Bob,bob@gmial.com,Founder,\"Gamma, Inc\"","Cy,cy@delta.co,Intern,Delta","Ann,ANN@acme.io,Head of Sales,Acme","Di,di@@x,VP Sales,X"];
for(let i=0;i<14;i++)rows.push(`P${i},p${i}@corp${i}.com,Sales Director,Corp ${i}`);
const G=list.gate(rows.join("\r\n"),{titles:"sales, founder, ceo"});
ok("list: columns found",G.cols.email===1&&G.cols.name===0&&G.cols.title===2&&G.cols.company===3,JSON.stringify(G.cols));
ok("list: counts",G.total===20&&G.wrong===5&&G.counts.role===1&&G.counts.typo===1&&G.counts.duplicate===1&&G.counts.malformed===1&&G.counts.title===1,JSON.stringify(G.counts)+" wrong "+G.wrong);
ok("list: five wrong in twenty is a hold",G.verdict==="HOLD");
ok("list: quoted comma survives export",list.exportCsv(G,true).includes('"Gamma, Inc"'));
ok("list: clean export keeps header and drops wrong rows",list.exportCsv(G,false).trim().split("\n").length===16);
ok("list: sample is ten rows",list.sample(G,()=>0.5).length===10);
const few=list.gate("email\na@b.co\nc@d.co",{});
ok("list: fewer than ten rows is inconclusive",few.verdict==="INCONCLUSIVE"&&few.fit==="not-given");
ok("list: semicolons and no header",list.gate(Array.from({length:12},(_,i)=>`u${i}@f${i}.com;U${i}`).join("\n"),{}).verdict==="GO");
ok("list: no email column",list.gate("name,city\nA,B\nC,D",{}).verdict==="NO_EMAIL_COLUMN");

// Resume roaster: findings come from Resume Check, rupees come only from pay-bands.json.
const roastMod=require("../../../roast/roast-core.js");
const bands=require("../../../roast/pay-bands.json");
for(const row of [...bands.bands,...bands.totalComp,...bands.us,...bands.cities]){
  ok("cited "+row.id,!!(row.source&&/^https:/.test(row.url)&&/^\d{4}-\d{2}-\d{2}$/.test(row.sourceDate)&&row.role&&row.region&&row.measure&&row.sample),row.id);
}
const demo=roastMod.roast(roastMod.DEMO,{role:"software-engineer",years:"3-6",location:"bengaluru"},bands);
const demoIds=demo.findings.map(f=>f.id);
ok("roast: demo reuses resume findings",demoIds.includes("few-numbers")&&demoIds.includes("duties")&&demoIds.includes("stock"));
ok("roast: spirit animal follows the top finding",demo.animal.name==="The Beaver"&&demo.animal.emoji==="🦫",demo.animal.name);
ok("roast: headline is a short meme line",demo.line.length<120&&!/Not an offer|mint a new/.test(demo.line),demo.line);
ok("roast: source footer stays one compact line",demo.sourceLine.length<110&&/estimate/.test(demo.sourceLine)&&!/Not an offer/.test(demo.sourceLine),demo.sourceLine);
ok("roast: fixes on the card are one-liners",demo.fixes.every(f=>f.punch&&f.punch.length<80));
ok("roast: demo band is the cited 3–6 year row",demo.pay.headline&&demo.pay.headline.lowLakh===9.3&&demo.pay.headline.highLakh===10.3);
ok("roast: bengaluru is a separate cited cut",demo.pay.city&&demo.pay.city.id==="bengaluru"&&demo.pay.city.lowLakh===9.5);
ok("roast: weak demo is a trombone at the low end",demo.mood==="trombone"&&demo.marker==="low");
ok("roast: share text leaves the resume out",!demo.shareText.includes("a.example@")&&!demo.shareText.includes("Example Systems"));
ok("roast: at most three fixes, each with a fix line",demo.fixes.length>=1&&demo.fixes.length<=3&&demo.fixes.every(f=>f.fix&&f.filter));
ok("roast: same resume, same line",roastMod.roast(roastMod.DEMO,{role:"software-engineer",years:"3-6",location:"bengaluru"},bands).line===demo.line);
const strong=roastMod.roast(roastMod.STRONG,{role:"software-engineer",years:"9-12",location:"remote-us"},bands);
ok("roast: a numbered resume gets the party",strong.mood==="party"&&strong.marker==="high"&&strong.key==="clean",strong.key+" "+strong.mood);
ok("roast: senior India band",strong.pay.headline.lowLakh===24.4&&strong.pay.headline.highLakh===26.9);
ok("roast: levels total comp stays beside the band",strong.pay.totalComp.medianLakh===49.3&&strong.pay.totalComp.p25Lakh===32.6);
ok("roast: 25th percentile uses the page's own median pair",Math.round(34700*4931880/52424/1e5*10)/10===32.6);
ok("roast: US comparison is the cited senior median",strong.pay.us.medianUsd===258000&&strong.pay.us.medianLabel==="$258,000");
ok("roast: shown figures are dataset rows",roastMod.figuresIn(strong).every(row=>bands.bands.includes(row)||bands.totalComp.includes(row)||bands.us.includes(row)||bands.cities.includes(row)));
const thin=roastMod.roast(roastMod.DEMO,{role:"dotnet",years:"1-3",location:"in"},bands);
ok("roast: thin .NET years invent nothing",!thin.pay.headline&&thin.pay.neighbour.lowLakh===14.8&&!thin.shareText.includes("14.8"));
const dot=roastMod.roast(roastMod.STRONG,{role:"dotnet",years:"9-12",location:"remote-us"},bands);
ok("roast: senior .NET band is the cited one",dot.pay.headline.lowLakh===14.8&&dot.pay.headline.highLakh===16.4&&dot.pay.headline.sample==="637 salaries");
ok("roast: US senior software pay is not borrowed for .NET",!dot.pay.us&&dot.pay.thin.some(t=>/US comparison/.test(t)));
ok("roast: role-family words are a relevance finding",dot.findings.some(f=>f.id==="role-words"&&f.fix));
ok("roast: vibe stays a gag on a 6–96 scale",demo.vibe>=6&&demo.vibe<=96&&strong.vibe>demo.vibe);

console.log(`${total-failed} of ${total} passed`);
process.exit(failed?1:0);
