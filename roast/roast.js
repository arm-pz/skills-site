/* Page behaviour for /roast/. The resume is read here and never sent anywhere.
   pdf.js and html-to-image are local files. Pay bands are fetched from this origin. */
var LINES_LOADING=[
  "A recruiter is judging you…",
  "Counting the times you wrote responsible…",
  "Looking for a number with the courage to show up…",
  "Asking the spreadsheet how it feels about this…"
];

var reduced=window.matchMedia("(prefers-reduced-motion: reduce)").matches;

function $(id){return document.getElementById(id);}
function el(tag,cls,txt){var e=document.createElement(tag);if(cls)e.className=cls;if(txt!=null)e.textContent=txt;return e;}
function say(msg,isErr){var n=$("status");n.textContent=msg||"";n.className=isErr?"err":"";}

function fillSelect(id,rows){
  var s=$(id);
  rows.forEach(function(r){
    var o=document.createElement("option");
    o.value=r.id;o.textContent=r.label;s.appendChild(o);
  });
}

function opts(){return {role:$("role").value,years:$("years").value,location:$("location").value};}

function finePrint(row){
  var p=el("p","fine");
  p.appendChild(document.createTextNode("Estimate. "));
  if(row.lowLakh!=null)p.appendChild(document.createTextNode(window.Roast.bandText(row)+". "));
  else if(row.medianLakh!=null)p.appendChild(document.createTextNode("Median ₹"+window.Roast.lakh(row.medianLakh)+" LPA total comp. "));
  else if(row.medianLabel)p.appendChild(document.createTextNode(row.medianLabel+" total comp. "));
  else if(row.averageLakh!=null)p.appendChild(document.createTextNode("Average ₹"+window.Roast.lakh(row.averageLakh)+" L. "));
  p.appendChild(document.createTextNode(row.role+", "+row.region+". "+row.measure+" "+row.sample+". "));
  if(row.p25Lakh!=null)p.appendChild(document.createTextNode("25th percentile about ₹"+window.Roast.lakh(row.p25Lakh)+" L ("+row.p25UsdLabel+"). "+row.p25Note+" "));
  else if(row.p25Label)p.appendChild(document.createTextNode("25th percentile "+row.p25Label+". "));
  var a=el("a",null,row.source);
  a.href=row.url;a.rel="noopener";a.target="_blank";
  p.appendChild(a);
  p.appendChild(document.createTextNode(", read "+row.sourceDate+". Not an employer's band. Not an offer."));
  if(row.note)p.appendChild(document.createTextNode(" "+row.note));
  if(row.yearsNote)p.appendChild(document.createTextNode(" "+row.yearsNote));
  return p;
}

function render(r){
  var card=el("article","card roast");
  card.id="ctc-card";
  card.appendChild(el("p","kicker",r.mood==="party"?"Confetti. What CTC does your resume deserve?":"Wah-wah. What CTC does your resume deserve?"));
  card.appendChild(el("div","stamp","Estimate"));
  var h=el("h3",null,r.role?r.role.label:"This resume");
  card.appendChild(h);
  var meta=el("p","pin-label",(r.years?r.years.label:"")+(r.location?" · "+r.location.label:""));
  card.appendChild(meta);

  var pay=r.pay;
  var range=el("p","range");
  if(pay.headline){
    range.appendChild(document.createTextNode(window.Roast.bandText(pay.headline)));
    var small=el("small",null,pay.headline.role+", "+pay.headline.region+" · annual band, stock excluded");
    range.appendChild(small);
  }else{
    range.appendChild(document.createTextNode("No cited band"));
    range.appendChild(el("small",null,"This role and experience are not in the dataset. Nothing was invented."));
  }
  card.appendChild(range);

  if(pay.headline){
    var pin=el("div","pin "+r.marker);
    pin.appendChild(el("i"));
    pin.setAttribute("role","img");
    var pinLabel=r.marker==="high"?"Arguing for the top of this cited band":r.marker==="low"?"Auditioning for the low end of this cited band":"Standing in the middle of this cited band, holding a polite sign";
    pin.setAttribute("aria-label",pinLabel);
    card.appendChild(pin);
    card.appendChild(el("p","pin-label",pinLabel+". The numbers above stay the source's full band. A better resume argues for the top of it. It does not mint a new rupee."));
  }

  card.appendChild(el("p","roast-line",r.line));
  var animal=el("div","animal");
  var who=el("p");
  who.appendChild(el("b",null,"Salary spirit animal: "+r.animal.name+"."));
  who.appendChild(document.createTextNode(" "+r.animal.why));
  animal.appendChild(who);
  card.appendChild(animal);

  var vibe=el("div","vibe");
  var meter=el("div","meter");
  var bar=el("i");
  bar.style.width=r.vibe+"%";
  meter.appendChild(bar);
  meter.setAttribute("role","meter");
  meter.setAttribute("aria-valuemin","0");
  meter.setAttribute("aria-valuemax","100");
  meter.setAttribute("aria-valuenow",String(r.vibe));
  meter.setAttribute("aria-label","Resume vibe meter, a joke, not a salary");
  vibe.appendChild(meter);
  vibe.appendChild(el("p",null,"Vibe meter: "+r.vibe+" / 100. A gag built from the findings. Not a recruiter's score and not a pay figure."));
  card.appendChild(vibe);

  pay.also.forEach(function(b){
    card.appendChild(el("p","also","Same experience, different title: "+b.role+" is "+window.Roast.bandText(b)+". Shown beside, not averaged."));
  });
  if(pay.totalComp){
    var tc=pay.totalComp;
    card.appendChild(el("p","aside","The other spreadsheet, "+tc.source+" total comp (stock included): median ₹"+window.Roast.lakh(tc.medianLakh)+" LPA"+(tc.p25Lakh!=null?", 25th about ₹"+window.Roast.lakh(tc.p25Lakh)+" L":"")+". "+tc.sample+". A different sample. Not added to the band above."));
  }
  if(pay.city){
    var c=pay.city;
    var cityLine=c.averageLakh!=null
      ?c.region+" average ₹"+window.Roast.lakh(c.averageLakh)+" L ("+c.role+"). An average, not your experience band."
      :c.region+": "+window.Roast.bandText(c)+" for the "+c.role+" title. A different cut from the band above.";
    card.appendChild(el("p","aside",cityLine));
  }
  if(pay.us){
    card.appendChild(el("p","aside","US comparison, "+pay.us.role+": median "+pay.us.medianLabel+" total comp, "+pay.us.sample+". Not a currency conversion and not a remote-India offer."));
  }
  if(!pay.headline&&pay.neighbour){
    card.appendChild(el("p","thin","Neighbour, not yours: "+pay.neighbour.role+" at another experience is "+window.Roast.bandText(pay.neighbour)+". It is cited so you can see what we have. It is not your estimate."));
  }
  pay.thin.forEach(function(t){card.appendChild(el("p","thin",t));});

  var shown=window.Roast.figuresIn(r);
  if(!pay.headline&&pay.neighbour){
    /* neighbour is included by figuresIn */
  }
  shown.forEach(function(row){card.appendChild(finePrint(row));});

  var box=$("result");
  box.textContent="";
  var stage=el("div","stage");
  stage.appendChild(card);
  if(r.mood==="party"&&!reduced){
    var conf=el("div","confetti");
    conf.setAttribute("aria-hidden","true");
    for(var i=0;i<16;i++){
      var bit=el("i");
      bit.style.left=(6+i*5.5)+"%";
      bit.style.animationDelay=(i*0.04)+"s";
      if(i%2)bit.style.background="var(--roast-ink)";
      conf.appendChild(bit);
    }
    stage.appendChild(conf);
  }else if(r.mood==="trombone"&&!reduced){
    card.classList.add("is-wah");
  }
  box.appendChild(stage);

  var fixes=el("section","fixes");
  fixes.appendChild(el("h3",null,"Three fixes that would help you argue for the top of the band"));
  fixes.appendChild(el("p","pin-label","From the findings, in recruiter-lens order: speed, evidence, clarity, relevance. They do not come with a made-up raise. Risk (gaps, short stints, title inflation) is not something this script can judge."));
  if(!r.fixes.length){
    fixes.appendChild(el("p",null,"The script did not find a fix that would change the argument. The band still depends on employer type more than on adjectives. career-track's rule stands: no source, no new range."));
  }else{
    var ol=el("ol");
    r.fixes.forEach(function(f,i){
      var li=el("li");
      li.appendChild(el("p","filter",(i+1)+". "+f.filter));
      li.appendChild(el("p",null,f.msg));
      li.appendChild(el("p",null,f.fix));
      ol.appendChild(li);
    });
    if(r.fixes.length<3)ol.appendChild(el("li",null,"The other slot"+(r.fixes.length===1?"s are":" is")+" empty. The script did not find more, and it will not invent a third scolding."));
    fixes.appendChild(ol);
  }
  box.appendChild(fixes);

  var scan=el("section","fixes");
  scan.appendChild(el("h3",null,"First scan: "+r.scan.seen+" of "+r.scan.of+" facts were easy to see"));
  scan.appendChild(el("p",null,r.scan.note));
  var row=el("div","scan-row");
  r.scan.items.forEach(function(it){
    var s=el("span",null,(it.ok?"Found: ":"Missing: ")+it.label);
    s.dataset.ok=it.ok?"yes":"no";
    row.appendChild(s);
  });
  scan.appendChild(row);
  box.appendChild(scan);

  var actions=el("div","actions");
  var png=el("button","btn btn-accent","Download the card as PNG");
  png.type="button";
  png.addEventListener("click",function(){downloadPng(card,png);});
  actions.appendChild(png);
  var share=el("a","btn btn-quiet","Share on X");
  share.target="_blank";
  share.rel="noopener";
  share.href="https://x.com/intent/post?text="+encodeURIComponent(r.shareText)+"&url="+encodeURIComponent(r.page);
  actions.appendChild(share);
  box.appendChild(actions);
  box.hidden=false;
}

function downloadPng(card,btn){
  btn.disabled=true;
  var prev=btn.textContent;
  btn.textContent="Drawing the card…";
  var finish=function(){btn.disabled=false;btn.textContent=prev;};
  var save=function(url){
    var a=document.createElement("a");
    a.href=url;a.download="what-ctc-does-your-resume-deserve.png";
    document.body.appendChild(a);a.click();a.remove();
    finish();
  };
  var bg=getComputedStyle(card).backgroundColor;
  if(window.htmlToImage&&window.htmlToImage.toPng){
    window.htmlToImage.toPng(card,{pixelRatio:2,cacheBust:true,backgroundColor:bg}).then(save).catch(function(){
      save(canvasCard(card));
    });
  }else save(canvasCard(card));
}

function canvasCard(card){
  var ink=getComputedStyle(card).color;
  var bg=getComputedStyle(card).backgroundColor;
  var accent=getComputedStyle(card.querySelector(".stamp")).color;
  var c=document.createElement("canvas");
  c.width=1200;c.height=1500;
  var g=c.getContext("2d");
  g.fillStyle=bg;g.fillRect(0,0,c.width,c.height);
  g.fillStyle=accent;g.fillRect(0,0,c.width,14);
  g.fillStyle=ink;
  g.font="600 28px sans-serif";
  g.fillText("What CTC does your resume deserve?",64,100);
  g.font="64px Georgia, serif";
  var lines=[];
  card.querySelectorAll("h3,.range,.roast-line,.animal b,.aside,.also,.thin").forEach(function(n){
    var t=n.textContent.replace(/\s+/g," ").trim();
    if(t)lines.push(t);
  });
  var y=180;
  g.font="42px Georgia, serif";
  lines.slice(0,8).forEach(function(t){
    wrap(g,t,64,y,1070,52).forEach(function(row){g.fillText(row,64,y);y+=56;});
    y+=12;
  });
  g.font="22px sans-serif";
  var fine=card.querySelector(".fine");
  g.fillStyle=fine?getComputedStyle(fine).color:ink;
  g.fillText("Estimate. skillsmith.tech/roast",64,y+20);
  return c.toDataURL("image/png");
}
function wrap(g,text,x,y,max){
  var words=text.split(" "),line="",out=[];
  words.forEach(function(w){
    var trial=line?line+" "+w:w;
    if(g.measureText(trial).width>max){if(line)out.push(line);line=w;}
    else line=trial;
  });
  if(line)out.push(line);
  return out;
}

function pause(ms){return reduced?Promise.resolve():new Promise(function(r){setTimeout(r,ms);});}

async function judging(){
  var box=$("judging");
  box.hidden=false;
  box.textContent="";
  box.appendChild(el("b",null,LINES_LOADING[0]));
  var ol=el("ol");
  LINES_LOADING.forEach(function(t,i){ol.appendChild(el("li",i?"":"is-on",t));});
  box.appendChild(ol);
  var items=ol.children;
  for(var i=1;i<items.length;i++){
    await pause(420);
    items[i].className="is-on";
  }
  await pause(280);
  box.hidden=true;
}

async function pdfText(file){
  if(file.size>8*1024*1024)throw new Error("That PDF is over 8 MB. Paste the text instead. Nothing was uploaded.");
  var buf=await file.arrayBuffer();
  var pdfjs=await import("/roast/vendor/pdf.min.js");
  pdfjs.GlobalWorkerOptions.workerSrc="/roast/vendor/pdf.worker.min.js";
  var doc=await pdfjs.getDocument({data:buf,isEvalSupported:false,disableFontFace:true}).promise;
  var parts=[];
  var n=Math.min(doc.numPages,8);
  for(var i=1;i<=n;i++){
    var page=await doc.getPage(i);
    var content=await page.getTextContent();
    parts.push(itemsToText(content.items));
  }
  return parts.join("\n").replace(/[ \t]+\n/g,"\n").replace(/\n{3,}/g,"\n\n").trim();
}

function itemsToText(items){
  var out=[],lastY=null;
  items.forEach(function(it){
    if(!it.str)return;
    var y=it.transform?it.transform[5]:null;
    if(lastY!=null&&y!=null&&Math.abs(y-lastY)>2)out.push("\n");
    else if(out.length&&out[out.length-1]!=="\n")out.push(" ");
    out.push(it.str);
    if(it.hasEOL){out.push("\n");lastY=null;}
    else if(y!=null)lastY=y;
  });
  return out.join("");
}

async function run(){
  var text=$("resume").value;
  if(!text.trim()){say("Paste a resume, drop a PDF, or try the demo.",true);$("resume").focus();return;}
  if(text.length>400000){say("That is too much text for one resume.",true);return;}
  say("");
  $("go").disabled=true;
  try{
    await judging();
    render(window.Roast.roast(text,opts(),window.PAY));
    say("Done in your browser. The resume was not uploaded.");
  }finally{$("go").disabled=false;}
}

async function boot(){
  var res=await fetch("/roast/pay-bands.json");
  if(!res.ok){say("The pay table failed to load. The resume was not sent anywhere.",true);return;}
  window.PAY=await res.json();
  fillSelect("role",window.PAY.roles);
  fillSelect("years",window.PAY.years);
  fillSelect("location",window.PAY.locations);
  $("years").value="3-6";
  $("form").addEventListener("submit",function(e){e.preventDefault();run();});
  $("sample").addEventListener("click",function(){
    $("resume").value=window.Roast.DEMO;
    $("role").value="software-engineer";
    $("years").value="3-6";
    $("location").value="bengaluru";
    run();
  });
  var drop=$("drop"),file=$("pdf");
  file.addEventListener("change",function(){if(file.files[0])takePdf(file.files[0]);});
  ["dragenter","dragover"].forEach(function(ev){
    drop.addEventListener(ev,function(e){e.preventDefault();drop.classList.add("is-over");});
  });
  ["dragleave","drop"].forEach(function(ev){
    drop.addEventListener(ev,function(e){e.preventDefault();drop.classList.remove("is-over");});
  });
  drop.addEventListener("drop",function(e){
    var f=e.dataTransfer&&e.dataTransfer.files&&e.dataTransfer.files[0];
    if(f)takePdf(f);
  });
}

async function takePdf(file){
  if(!/pdf$/i.test(file.type)&&!/\.pdf$/i.test(file.name)){say("That file is not a PDF. Paste the text, or choose a PDF.",true);return;}
  say("Reading the PDF in your browser…");
  try{
    var text=await pdfText(file);
    if(!text||text.length<40){
      say("This PDF did not give up enough text. It may be a scan. Paste the words instead. Nothing was uploaded.",true);
      return;
    }
    $("resume").value=text;
    say("Text pulled from the PDF on this device. Nothing was uploaded. Roast it when you are ready.");
  }catch(err){
    say(err&&err.message?err.message:"Could not read that PDF. Paste the text instead. Nothing was uploaded.",true);
  }
}

boot();
