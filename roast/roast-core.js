/* Resume roaster core. Reuses Resume Check (the scriptable part of recruiter-lens) and
   turns those findings into a roast, a spirit animal and up to three fixes. Pay figures
   are looked up from roast/pay-bands.json. This file never invents a rupee or dollar
   amount: a missing band stays missing. Runs in the browser and in Node. */
(function(root){
  var ResumeCheck=(typeof module!=="undefined"&&module.exports)?require("../resume/resume-core.js"):root.ResumeCheck;

  var ROLE_WORDS={
    "software-engineer":/\b(software|engineer|developer|sde|programmer|backend|front[- ]?end|full[- ]?stack)\b/i,
    "dotnet":/\.net\b|dotnet|\bc#\b|csharp|asp\.net|dot\s*net/i
  };
  var TITLE_WORD=/\b(engineer|developer|designer|manager|analyst|scientist|consultant|architect|lead|intern|programmer)\b/i;
  var PRIORITY=["no-email","few-numbers","duties","stock","sections","role-words","first-person","long","no-phone"];
  var FILTERS={
    "no-email":"Speed","no-phone":"Speed","long":"Speed","title":"Speed",
    "few-numbers":"Evidence","duties":"Evidence",
    "stock":"Clarity","first-person":"Clarity","sections":"Clarity",
    "role-words":"Relevance"
  };

  /* Short meme lines. Each one is built from the counts Resume Check actually made. */
  var LINES={
    "no-email":[
      function(){return "Great story. No inbox. The reply is doing laps.";},
      function(){return "A recruiter liked this and had nowhere to send the high-five.";}
    ],
    "few-numbers":[
      function(c){return c.bullets?(c.numbered+" of "+c.bullets+" bullets brought a number. The rest brought a mood."):"The bullets brought a mood, not a count.";},
      function(c){return (c.bullets-c.numbered)+" bullets with no scoreboard. Recruiters love a scoreboard.";}
    ],
    "duties":[
      function(c){
        if(c.responsible>=1)return "Your resume says \"responsible for\" "+c.responsible+" time"+(c.responsible===1?"":"s")+". Recruiters said \"next.\"";
        return c.duties+" duty phrases. Zero plot twists. Next tab.";
      },
      function(c){return c.duties+" duty lines. The job description did the talking.";}
    ],
    "stock":[
      function(c){return c.stock+" poster phrase"+(c.stock===1?"":"s")+". The break room wants them back.";},
      function(){return "\"Results-driven\" applied. It did not bring a result.";}
    ],
    "sections":[
      function(){return "Experience, Education, Skills went out for chai.";},
      function(){return "A parser looked for the chapter titles and found a novel.";}
    ],
    "role-words":[
      function(){return "The job you picked is not in the first lines. Scavenger hunt.";}
    ],
    "first-person":[
      function(c){return "\"I\" and \"my\" show up "+c.me+" times. The verb is still in the queue.";}
    ],
    "long":[
      function(c){return c.words+" words. The first scan left at the intermission.";}
    ],
    "no-phone":[
      function(){return "Email: yes. Phone: the ghost left it at home.";}
    ],
    "clean":[
      function(c){return c.numbered+" of "+c.bullets+" bullets brought receipts. The spreadsheet sat up.";},
      function(){return "Verbs, numbers, a way to reach you. Rude of this to be so hireable.";}
    ],
    "thin-text":[
      function(){return "This is a snack, not a resume. Paste the meal.";}
    ]
  };

  var ANIMALS={
    "no-email":[{emoji:"🍾",name:"The Corked Bottle",gag:"Great story. Nobody can write back."}],
    "few-numbers":[{emoji:"🦫",name:"The Beaver",gag:"Builds dams. Forgets to count them."}],
    "duties":[{emoji:"🥸",name:"The Moustache",gag:"Wearing the job description as a costume."}],
    "stock":[{emoji:"🪧",name:"The Poster",gag:"Motivational. Interchangeable. Already on the wall."}],
    "sections":[{emoji:"📚",name:"The Untitled Novel",gag:"The plot might be fine. The index is a rumour."}],
    "role-words":[{emoji:"🧳",name:"The Tourist",gag:"Lovely visit. The postcard never says where."}],
    "first-person":[{emoji:"📔",name:"The Diary",gag:"Wants benefits. Has not met a verb."}],
    "long":[{emoji:"🎬",name:"The Director's Cut",gag:"Nobody asked for the commentary track."}],
    "no-phone":[{emoji:"👻",name:"The Polite Ghost",gag:"You may write. You may not call."}],
    "clean":[{emoji:"🐕",name:"The Spreadsheet Retriever",gag:"Brought the numbers. Used a coaster."}],
    "thin-text":[{emoji:"🗒️",name:"The Sticky Note",gag:"Business casual. The career is not on the note."}]
  };

  var PUNCH={
    "no-email":"Put an email in the first lines.",
    "few-numbers":"Add a real number to three bullets. Years don't count.",
    "duties":"Swap \"responsible for\" for what actually changed.",
    "stock":"Retire the poster phrases. One fact only you can claim.",
    "sections":"Add Experience, Education, Skills. Own line, plain words.",
    "role-words":"Put the title you really hold in the first lines.",
    "first-person":"Start with the verb. \"I\" can wait for the interview.",
    "long":"Cut it toward two pages. The sequel can wait.",
    "no-phone":"Add a phone number if you are happy to be called."
  };

  var BADGE={
    low:{name:"NEEDS A NUMBER",hr:"HR? not yet"},
    mid:{name:"MID-TIER MAGIC",hr:"HR? circling it"},
    high:{name:"CERTIFIED SPREADSHEET WARRIOR",hr:"HR? stamp it"}
  };

  function hash(text){
    var h=2166136261;
    var s=String(text);
    for(var i=0;i<s.length;i++){h^=s.charCodeAt(i);h=Math.imul(h,16777619);}
    return h>>>0;
  }
  function pick(list,seed){return list[seed%list.length];}
  function lakh(n){
    var s=(Math.round(n*10)/10).toFixed(1).replace(/\.0$/,"");
    return s;
  }
  function bandText(b){return "₹"+lakh(b.lowLakh)+"–"+lakh(b.highLakh)+" LPA";}
  function byId(list,id){for(var i=0;i<list.length;i++)if(list[i].id===id)return list[i];return null;}

  function findingRank(f){
    var i=PRIORITY.indexOf(f.id);
    return (i<0?50:i)+(f.level==="FAIL"?0:100);
  }

  function extraFindings(text,check,roleId){
    var out=[];
    var re=ROLE_WORDS[roleId];
    if(re&&!re.test(text)){
      out.push({level:"WARN",id:"role-words",
        msg:"The words for this role family do not appear",
        why:"recruiter-lens's first-impression scan looks for a title that matches the role. Its relevance filter asks whether fit is obvious or buried.",
        fix:"Put the title you actually hold in the first lines, using the words a screener expects for this role. Do not add a title you have not held."});
    }
    if(check.words<150){
      out.push({level:"WARN",id:"thin-text",
        msg:"Only "+check.words+" words, which is too little to roast properly",
        why:"Resume Check skips length when the paste is this short. A first scan has almost nothing to find.",
        fix:"Paste the whole resume, including the experience section."});
    }
    return out;
  }

  function scan(text,check){
    var head=String(text).split("\n").filter(function(l){return l.trim();}).slice(0,8).join("\n");
    var sectionMsg=(check.findings.filter(function(f){return f.id==="sections";})[0]||{}).msg||"";
    var items=[
      {id:"email",ok:check.findings.every(function(f){return f.id!=="no-email";}),label:"An email in the body"},
      {id:"title",ok:TITLE_WORD.test(head),label:"A role word in the first lines"},
      {id:"experience",ok:sectionMsg.indexOf("Experience")<0,label:"A plain Experience heading"},
      {id:"education",ok:sectionMsg.indexOf("Education")<0,label:"A plain Education heading"},
      {id:"length",ok:check.words>=150,label:"Enough text for a first pass"}
    ];
    var seen=items.filter(function(it){return it.ok;}).length;
    return {seen:seen,of:items.length,items:items,
      note:"The scriptable part of recruiter-lens's first-impression scan. A commonly cited heuristic is 6 to 8 seconds, and that is a tendency, not a measurement. This counts five facts a script can see."};
  }

  function vibeOf(check,findings){
    var vibe=64;
    findings.forEach(function(f){
      if(f.id==="thin-text")return;
      vibe+=f.level==="FAIL"?-16:-7;
    });
    if(check.bullets>=3&&check.withNumber/check.bullets>=0.5)vibe+=14;
    if(!findings.some(function(f){return f.id==="stock"||f.id==="duties";}))vibe+=8;
    return Math.max(6,Math.min(96,vibe));
  }

  function markerOf(check,findings){
    var fails=findings.filter(function(f){return f.level==="FAIL"&&f.id!=="thin-text";}).length;
    var share=check.bullets>=3?check.withNumber/check.bullets:null;
    if(fails>=2||(share!==null&&share<0.3))return "low";
    if(fails===0&&share!==null&&share>=0.5)return "high";
    return "mid";
  }

  function lookup(data,roleId,years,location){
    var mine=data.bands.filter(function(b){return b.roleId===roleId&&b.years===years;});
    var headline=mine.filter(function(b){return !b.altTitle;})[0]||null;
    var also=mine.filter(function(b){return b.altTitle;});
    var total=(data.totalComp||[]).filter(function(b){return b.roleId===roleId&&b.years===years;})[0]||null;
    var city=null;
    if(location!=="in"&&location!=="in-other"&&location!=="remote-us"){
      city=(data.cities||[]).filter(function(c){
        return c.id===location&&c.roleId===roleId&&c.appliesToYears.indexOf(years)>=0;
      })[0]||null;
    }
    var us=location==="remote-us"?((data.us||[]).filter(function(b){return b.roleId===roleId&&b.years===years;})[0]||null):null;
    var neighbour=null;
    var thin=[];
    if(!headline){
      var sameRole=data.bands.filter(function(b){return b.roleId===roleId&&!b.altTitle;});
      neighbour=sameRole[0]||null;
      thin.push(sameRole.length
        ?"No cited band for this role at this experience. The only rows we have are for a different experience, so they are neighbours, not your estimate."
        :"No cited band for this role. The card will not invent one.");
    }
    if((location!=="in"&&location!=="remote-us")&&!city){
      thin.push(location==="in-other"
        ?"Other Indian cities are not broken out in this dataset. The India figure is the one we can cite. Your city is in the ensemble, wearing a very small hat."
        :"No city split in this dataset for this title and experience. Showing the India figure. The city asked. The spreadsheet shrugged.");
    }
    if(location==="remote-us"&&!us){
      thin.push("No US comparison in this dataset for this role and experience. We only fetched entry-level and senior software-engineer total comp, and we will not dress another job up as yours.");
    }
    return {headline:headline,also:also,totalComp:total,city:city,us:us,neighbour:neighbour,thin:thin};
  }

  var MONTHS=["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"];
  function prettyDate(iso){
    var p=String(iso||"").split("-");
    if(p.length!==3)return iso||"";
    return String(Number(p[2]))+" "+MONTHS[Number(p[1])-1]+" "+p[0];
  }
  function sourceName(row){
    return String(row.source||"").replace(", as quoted by Masai School"," via Masai");
  }
  function sourceLine(row){
    if(!row)return "Source: no cited row for this experience · estimate";
    return "Source: "+sourceName(row)+" · read "+prettyDate(row.sourceDate)+" · estimate";
  }
  function counts(text,check,findings){
    function n(id){
      var f=findings.filter(function(x){return x.id===id;})[0];
      if(!f)return 0;
      var m=/^(\d+)/.exec(f.msg);
      return m?Number(m[1]):1;
    }
    return {
      responsible:(String(text).match(/responsible for/gi)||[]).length,
      duties:n("duties"),
      stock:n("stock"),
      me:(String(text).match(/\b(I|I'm|I've|my|me)\b/g)||[]).length,
      numbered:check.withNumber,
      bullets:check.bullets,
      words:check.words
    };
  }

  function cite(row){
    if(!row)return "";
    var bits=[row.source,row.role,row.region,row.sample,"read "+row.sourceDate];
    if(row.lowLakh!=null)bits.unshift(bandText(row));
    else if(row.medianLakh!=null)bits.unshift("median ₹"+lakh(row.medianLakh)+" LPA");
    else if(row.medianLabel)bits.unshift(row.medianLabel);
    else if(row.averageLakh!=null)bits.unshift("average ₹"+lakh(row.averageLakh)+" L");
    return bits.filter(Boolean).join(" · ");
  }

  /* text, opts {role, years, location}, data: the pay-bands object.
     Returns a card model. Numbers on it are pointers into data, never new amounts. */
  function roast(text,opts,data){
    opts=opts||{};
    var raw=String(text||"");
    var check=ResumeCheck.check(raw,"");
    var findings=check.findings.concat(extraFindings(raw,check,opts.role));
    findings.sort(function(a,b){return findingRank(a)-findingRank(b);});
    var primary=findings.filter(function(f){return f.id!=="thin-text";})[0];
    var key=!raw.trim()?"thin-text":(check.words<80?"thin-text":(primary?primary.id:"clean"));
    if(LINES[key]==null)key="clean";
    var seed=hash(key+"\n"+raw);
    var stats=counts(raw,check,findings);
    var animal=pick(ANIMALS[key]||ANIMALS.clean,seed);
    var lineFn=pick(LINES[key],seed>>>3);
    var line=lineFn(stats);
    var pay=lookup(data,opts.role,opts.years,opts.location);
    var vibe=raw.trim()?vibeOf(check,findings):8;
    var marker=raw.trim()?markerOf(check,findings):"low";
    var mood=vibe>=62?"party":"trombone";
    var badge=key==="thin-text"?{name:"SNACK RESUME",hr:"HR? come back"}:BADGE[marker];
    var fixes=findings.filter(function(f){return f.id!=="thin-text"&&PUNCH[f.id];}).slice(0,3).map(function(f){
      return {id:f.id,filter:FILTERS[f.id]||"Clarity",msg:f.msg,fix:f.fix,punch:PUNCH[f.id],level:f.level};
    });
    if(!fixes.length){
      fixes=key==="thin-text"
        ?[{id:"thin-text",filter:"Speed",punch:"Paste the whole resume. This one is a snack.",fix:"Paste the whole resume.",level:"WARN"}]
        :[
          {id:"keep-numbers",filter:"Evidence",punch:"Keep the numbers you can defend.",fix:"Keep the numbers you can defend.",level:"PASS"},
          {id:"keep-plain",filter:"Clarity",punch:"Leave the poster phrases in the bin.",fix:"Leave the poster phrases in the bin.",level:"PASS"},
          {id:"keep-payer",filter:"Relevance",punch:"Who pays still moves this band the most.",fix:"Who pays still moves this band the most.",level:"PASS"}
        ];
    }
    var role=byId(data.roles,opts.role);
    var years=byId(data.years,opts.years);
    var loc=byId(data.locations,opts.location);
    var footer=sourceLine(pay.headline);
    var rangeBit=pay.headline?bandText(pay.headline)+", an estimate":"No cited band for this one";
    var share=["My salary spirit animal is "+animal.name+". "+animal.gag,rangeBit,"What CTC does yours deserve?"].join(" ");
    return {
      check:check,
      findings:findings,
      scan:scan(raw,check),
      key:key,
      line:line,
      animal:animal,
      vibe:vibe,
      marker:marker,
      mood:mood,
      badge:badge,
      fixes:fixes,
      pay:pay,
      sourceLine:footer,
      role:role,years:years,location:loc,
      shareText:share,
      page:"https://skillsmith.tech/roast/"
    };
  }

  function figuresIn(result){
    var rows=[];
    var p=result.pay;
    if(p.headline)rows.push(p.headline);
    p.also.forEach(function(b){rows.push(b);});
    if(p.totalComp)rows.push(p.totalComp);
    if(p.city)rows.push(p.city);
    if(p.us)rows.push(p.us);
    if(!p.headline&&p.neighbour)rows.push(p.neighbour);
    return rows;
  }

  var DEMO=[
  "A. Example",
  "Software engineer · Bengaluru · a.example@example.com · +91 90000 00000",
  "",
  "Summary",
  "I am a results-driven professional with a proven track record and a passion for excellence. I love my work and my team, and I am a team player who is highly motivated to join a dynamic company.",
  "",
  "Experience",
  "Software Engineer, Example Systems · 2022 to now",
  "- Responsible for the payments service and the billing page",
  "- Helped the team with onboarding for new customers",
  "- Worked on internal tools for the finance group",
  "- Assisted with the migration of a reporting job",
  "- I improved my dashboard so my team could see it",
  "",
  "Associate Software Engineer, Example Systems · 2019 to 2022",
  "- Tasked with supporting the admin console",
  "- Participated in planning meetings every week",
  "- Involved in the release checklist for the web app",
  "",
  "Education",
  "B.Tech, Example Institute",
  "",
  "Skills",
  "Java, SQL",
  "",
  "I enjoy learning, and I believe my communication skills are excellent. I am looking for a role where I can grow."
].join("\n");

  var STRONG="Ada Sample\nada.sample@example.com | +91 98000 11111\nSenior software engineer · Bengaluru\n\nSummary\nSoftware engineer focused on payments. The bullets below are the work, with the figures from those projects. Northwind Labs sells billing software to merchants in India. Example Systems ran payroll for mid-size firms, and both roles were hands-on engineering.\n\nExperience\nSenior Software Engineer, Northwind Labs · 2018 to 2026\n- Cut checkout latency from 800ms to 220ms for 2 million monthly sessions\n- Led a team of 6 to ship billing v2, lifting successful payments by 9%\n- Built the refunds API used by 40,000 merchants in the first year\n- Reduced failed payouts from 4.2% to 1.1% after rewriting the retry path\n\nSoftware Engineer, Example Systems · 2015 to 2018\n- Shipped the first card vault, which stored tokens for 120,000 customers\n- Shortened month-end close from 6 days to 2 by replacing a manual ledger\n\nEducation\nB.Tech Computer Science, Example Institute\n\nSkills\nJava, SQL, distributed systems\n";

  var api={roast:roast,hash:hash,bandText:bandText,lakh:lakh,figuresIn:figuresIn,cite:cite,DEMO:DEMO,STRONG:STRONG,PRIORITY:PRIORITY};
  if(typeof module!=="undefined"&&module.exports)module.exports=api;else root.Roast=api;
})(typeof self!=="undefined"?self:this);
