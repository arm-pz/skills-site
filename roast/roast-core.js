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

  var LINES={
    "no-email":[
      "A recruiter who likes this has nowhere to send the reply. The resume is a message in a bottle, and the cork is still in.",
      "The first scan looks for a way to reach you. This one offers a personality and no inbox.",
      "Contact details are the least romantic line on a resume and the one that gets you a conversation. Yours went out for tea.",
      "Somewhere an interested recruiter is holding this page and a phone with nobody's number in it."
    ],
    "few-numbers":[
      "A recruiter just sprinted past every bullet that did not carry a number. Several of yours waved.",
      "These bullets name the chores. They do not say what changed. The spreadsheet is unimpressed, kindly.",
      "A number would have been a plot twist. Right now this is a list of duties with good posture.",
      "How many, how fast, compared with what? The bullets heard the question and changed the subject."
    ],
    "duties":[
      "\"Responsible for\" is the resume equivalent of \"I was in the room.\" The room is not the achievement.",
      "A duty says what the job was. A screener is looking for what you did with it, and this draft keeps introducing the job.",
      "These lines describe a seat. The person who sat in it is implied, like a narrator who never appears.",
      "Helped, worked on, responsible for: a chorus of almost. Start the line with the verb you actually did."
    ],
    "stock":[
      "\"Results-driven\" could be on anyone's resume, including the printer's. It spent a line the first scan might have used.",
      "A stock phrase is a motivational poster that applied for the job. The poster did not get the interview.",
      "These phrases tell a reader nothing that is only true of you. They are very confident about it.",
      "Proven track record, team player, passion for: the greatest hits of resumes that all sound like each other."
    ],
    "sections":[
      "Applicant tracking systems sort a resume by its headings. This one hid the chapters and hoped for the best.",
      "Experience, Education, Skills: three plain words, each on its own line. Without them a parser files your work under miscellaneous.",
      "The story may be good. The headings that would let a machine find it went out for a walk.",
      "A novel with the chapter titles torn out is still a novel. It is also a hard thing to screen in six seconds."
    ],
    "role-words":[
      "The role you picked barely appears in the text. A first scan is looking for that title, and it is currently on a scavenger hunt.",
      "Relevance, in recruiter-lens's words: fit should be obvious, not buried. The words for this role family are buried or absent.",
      "You asked what this resume deserves for that job. The resume has not yet mentioned the job.",
      "Put the real title you hold in the first lines, where a six-second scan looks. Do not borrow a title you have not held."
    ],
    "first-person":[
      "\"I\" and \"my\" are eating the start of the lines, which is where the verb wanted to sit.",
      "A resume is not a diary, even a charming one. Start the bullet with what you did.",
      "First person makes the line about the subject. A screener already knows the subject is you.",
      "Cut, built, led: the verb can go first. \"I\" can wait in the interview, where it belongs."
    ],
    "long":[
      "Past two pages, the second half is rarely read on a first pass. This one brought the director's cut.",
      "Length is a speed problem. A first scan will not reach the good part if the good part is on page three.",
      "Older roles can be a line each. This draft gave them a full chapter and a footnote.",
      "The words are many. The seconds in a first scan are not."
    ],
    "no-phone":[
      "There is an email, which is a start. A lot of recruiters call before they write, and the phone line is empty.",
      "You can be reached in writing. The \"may I call you\" crowd is still looking for a number.",
      "Email present, phone absent. A polite ghost: contactable, but only by letter."
    ],
    "clean":[
      "This one has a way to reach you, and the bullets say what changed. The spreadsheet actually sat up.",
      "Verbs, numbers, plain headings. Rude of this resume to be so reasonable. The roast came out warm.",
      "A first scan can find the role, the contact line and a result. That is the whole trick, and you did it.",
      "The pay band does not jump because the bullets are shiny. Employer type moves it more than adjectives do. The adjectives, though, are behaving."
    ],
    "thin-text":[
      "There is not enough resume here to roast. Paste the whole thing. A haiku cannot carry a CTC.",
      "Too few words to judge. The spirit animal is withholding comment until the experience section arrives.",
      "This looks like a snippet, not a resume. The band below is still a real cited band. The roast is waiting for the rest."
    ]
  };

  var ANIMALS={
    "no-email":[["a message in a bottle with the cork still in","It has a story and no address."],["a carrier pigeon that forgot the street","Keen. Directionally challenged."]],
    "few-numbers":[["a calculator with stage fright","It knows the work happened. It will not say by how much."],["a ruler that refuses to measure","Very supportive. Useless at scale."]],
    "duties":[["a job description in a fake moustache","It is wearing your name. It is still the job description."],["a name badge that learned to type","Present, accountable, and oddly free of outcomes."]],
    "stock":[["a motivational poster that applied","Inspiring. Interchangeable. Already on the break-room wall."],["a greeting card with a work history","Warm wishes. No metrics."]],
    "sections":[["a novel with the chapter titles torn out","The plot may be fine. The index is a rumour."],["a filing cabinet that ate its labels","Everything is in there. Good luck."]],
    "role-words":[["a tourist in this job family","Lovely visit. The postcard never says where."],["a transfer passenger between titles","The role you picked is still at the other gate."]],
    "first-person":[["a diary that wants benefits","Dear recruiter, today I felt responsible."],["a memoir wearing a suit","First person, full benefits, verb still in the queue."]],
    "long":[["a director's cut of a resume","The theatrical version was two pages. This one has a commentary track."],["an encyclopedia that missed its stop","Thorough. The first scan got off at page one."]],
    "no-phone":[["a very polite ghost","You may write. You may not call."],["an email with no doorbell","The letter arrives. The knock does not."]],
    "clean":[["a golden retriever with a spreadsheet","Friendly, specific, and weirdly employable."],["a well-fed spreadsheet","It brought numbers to dinner and used a coaster."]],
    "thin-text":[["a haiku that wants a sign-on bonus","Short. Atmospheric. Under-evidenced."],["a sticky note in business casual","The intention is clear. The career is not on the note."]]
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
    var animalPair=pick(ANIMALS[key]||ANIMALS.clean,seed);
    var line=pick(LINES[key],seed>>>3);
    var pay=lookup(data,opts.role,opts.years,opts.location);
    var vibe=raw.trim()?vibeOf(check,findings):8;
    var marker=raw.trim()?markerOf(check,findings):"low";
    var mood=vibe>=62?"party":"trombone";
    var fixes=findings.filter(function(f){return f.id!=="thin-text"&&f.fix;}).slice(0,3).map(function(f){
      return {id:f.id,filter:FILTERS[f.id]||"Clarity",msg:f.msg,fix:f.fix,level:f.level};
    });
    var role=byId(data.roles,opts.role);
    var years=byId(data.years,opts.years);
    var loc=byId(data.locations,opts.location);
    var rangeBit;
    if(pay.headline)rangeBit="Cited estimate (not an offer): "+bandText(pay.headline)+", "+pay.headline.role+", "+pay.headline.region+", "+(years?years.label:"")+".";
    else rangeBit="The spreadsheet had no cited band for this role and experience, and it refused to invent one.";
    var share=["My resume's salary spirit animal is "+animalPair[0]+".",rangeBit,"What CTC does yours deserve?"].join(" ");
    return {
      check:check,
      findings:findings,
      scan:scan(raw,check),
      key:key,
      line:line,
      animal:{name:animalPair[0],why:animalPair[1]},
      vibe:vibe,
      marker:marker,
      mood:mood,
      fixes:fixes,
      pay:pay,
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
