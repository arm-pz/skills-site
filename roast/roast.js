/* Page behaviour for /roast/. The resume is read here and never sent anywhere.
   pdf.js and html-to-image are local files. Pay bands are fetched from this origin. */
var BEATS=[
  ["🧐","A recruiter is putting on the tiny glasses…"],
  ["👀","Six-second scan. Blink and the verb is gone…"],
  ["🧮","Counting every \"responsible for\" like a jump scare…"],
  ["🦫","The beaver is looking for a number. Nervously…"],
  ["🔏","Warming up a very unofficial stamp…"]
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

function chipFor(pay){
  if(pay.us)return "US sticker: "+pay.us.medianLabel+" total comp";
  if(pay.totalComp)return "Other spreadsheet: ₹"+window.Roast.lakh(pay.totalComp.medianLakh)+" L total comp";
  if(pay.city&&pay.city.lowLakh!=null)return pay.city.region.split(",")[0]+" cut: "+window.Roast.bandText(pay.city);
  if(pay.city&&pay.city.averageLakh!=null)return pay.city.region.split(",")[0]+" average ₹"+window.Roast.lakh(pay.city.averageLakh)+" L";
  return "";
}

function sourceBlock(r){
  var details=el("details","sources");
  var sum=el("summary",null,"Where these numbers come from");
  details.appendChild(sum);
  details.appendChild(el("p",null,"Market estimates from the sources below, each with a role, a region and a date. One label for the lot: not your employer's band, and not an offer."));
  window.Roast.figuresIn(r).forEach(function(row){
    var p=el("p");
    var bit="";
    if(row.lowLakh!=null)bit=window.Roast.bandText(row)+". ";
    else if(row.medianLakh!=null)bit="Median ₹"+window.Roast.lakh(row.medianLakh)+" LPA. ";
    else if(row.medianLabel)bit=row.medianLabel+". ";
    else if(row.averageLakh!=null)bit="Average ₹"+window.Roast.lakh(row.averageLakh)+" L. ";
    p.appendChild(document.createTextNode(bit+row.role+", "+row.region+". "+row.measure+" "+row.sample+". "));
    if(row.p25Note)p.appendChild(document.createTextNode(row.p25Note+" "));
    var a=el("a",null,row.source);
    a.href=row.url;a.rel="noopener";a.target="_blank";
    p.appendChild(a);
    p.appendChild(document.createTextNode(", read "+row.sourceDate+"."));
    if(row.note)p.appendChild(document.createTextNode(" "+row.note));
    if(row.yearsNote)p.appendChild(document.createTextNode(" "+row.yearsNote));
    if(row.altTitle)p.appendChild(document.createTextNode(" Different title, shown beside the main band, not averaged."));
    details.appendChild(p);
  });
  if(r.pay.neighbour&&!r.pay.headline){
    details.appendChild(el("p",null,"The card has no band because this role and experience are not in the file. A neighbour row exists for a different experience. It is in the list above and it is not yours."));
  }
  r.pay.thin.forEach(function(t){details.appendChild(el("p",null,t));});
  return details;
}

function render(r){
  var card=el("article","card roast");
  card.id="ctc-card";
  card.appendChild(el("p","badge",r.badge.name));
  card.appendChild(el("p","hr-stamp",r.badge.hr));
  var h=el("h3","roast-line",r.line);
  card.appendChild(h);

  var mid=el("div","mid");
  var animal=el("div","animal");
  animal.appendChild(el("span","emoji",r.animal.emoji));
  animal.lastChild.setAttribute("aria-hidden","true");
  var who=el("p");
  who.appendChild(el("b",null,r.animal.name));
  who.appendChild(el("span",null,r.animal.gag));
  animal.appendChild(who);
  mid.appendChild(animal);
  var payblock=el("div","payblock");
  var pay=r.pay;
  if(pay.headline){
    payblock.appendChild(el("p","range",window.Roast.bandText(pay.headline)));
    var meta=(r.role?r.role.label:"")+(r.years?" · "+r.years.label:"")+(r.location?" · "+r.location.label:"");
    payblock.appendChild(el("p","paymeta",meta));
  }else{
    payblock.appendChild(el("p","range","No cited band"));
    payblock.appendChild(el("p","paymeta","The spreadsheet left the chat."));
  }
  var chip=chipFor(pay);
  if(chip)payblock.appendChild(el("p","chip",chip));
  mid.appendChild(payblock);
  card.appendChild(mid);

  var punches=el("ol","punches");
  if(!r.fixes.length)punches.appendChild(el("li",null,"Nothing left to tease. The band still depends on who pays."));
  r.fixes.forEach(function(f){punches.appendChild(el("li",null,f.punch));});
  card.appendChild(punches);
  card.appendChild(el("p","src",r.sourceLine));

  var box=$("result");
  box.textContent="";
  var stage=el("div","stage");
  stage.appendChild(card);
  if(r.mood==="party"&&!reduced){
    var conf=el("div","confetti");
    conf.setAttribute("aria-hidden","true");
    var bits=["🎉","✨","🪙","⭐","🎊"];
    for(var i=0;i<18;i++){
      var bit=el("i",null,bits[i%bits.length]);
      bit.style.left=(4+i*5.2)+"%";
      bit.style.animationDelay=(i*0.04)+"s";
      conf.appendChild(bit);
    }
    stage.appendChild(conf);
  }else if(r.mood==="trombone"&&!reduced){
    card.classList.add("is-wah");
    var horn=el("div","reaction is-wah","🎺");
    horn.setAttribute("aria-hidden","true");
    stage.appendChild(horn);
    setTimeout(function(){if(horn.parentNode)horn.remove();},1800);
  }
  box.appendChild(stage);
  box.appendChild(sourceBlock(r));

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
  var frame=document.createElement("div");
  frame.style.cssText="position:fixed;left:0;top:0;width:1200px;height:675px;z-index:20;pointer-events:none;background:transparent;";
  var shot=card.cloneNode(true);
  shot.removeAttribute("id");
  shot.style.width="1200px";
  shot.style.height="675px";
  shot.style.maxWidth="none";
  shot.style.aspectRatio="auto";
  shot.style.position="relative";
  shot.style.left="0";
  shot.style.top="0";
  frame.appendChild(shot);
  document.body.appendChild(frame);
  var bg=getComputedStyle(card).backgroundColor;
  var done=function(url){frame.remove();save(url);};
  if(window.htmlToImage&&window.htmlToImage.toPng){
    window.htmlToImage.toPng(shot,{width:1200,height:675,pixelRatio:1,cacheBust:true,backgroundColor:bg}).then(function(url){
      if(url.length<80000)done(canvasCard(card));
      else done(url);
    }).catch(function(){done(canvasCard(card));});
  }else done(canvasCard(card));
}

function canvasCard(card){
  var ink=getComputedStyle(card).color;
  var bg=getComputedStyle(card).backgroundColor;
  var accent=getComputedStyle(card.querySelector(".badge")).backgroundColor;
  var c=document.createElement("canvas");
  c.width=1200;c.height=675;
  var g=c.getContext("2d");
  g.fillStyle=bg;g.fillRect(0,0,1200,675);
  g.strokeStyle=accent;g.lineWidth=14;g.strokeRect(8,8,1184,659);
  g.fillStyle=ink;
  g.font="italic 48px Georgia, serif";
  var y=90;
  var headline=(card.querySelector(".roast-line")||{}).textContent||"";
  wrap(g,headline,48,y,780).forEach(function(row){g.fillText(row,48,y);y+=56;});
  g.font="64px Georgia, serif";
  var range=(card.querySelector(".range")||{}).textContent||"";
  g.fillText(range,48,360);
  g.font="28px sans-serif";
  var animal=(card.querySelector(".animal")||{}).textContent||"";
  g.fillText(animal.replace(/\s+/g," ").trim().slice(0,80),48,440);
  g.font="22px sans-serif";
  var src=(card.querySelector(".src")||{}).textContent||"";
  g.fillText(src,48,620);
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
  var face=el("span","face",BEATS[0][0]);
  face.setAttribute("aria-hidden","true");
  var line=el("b",null,BEATS[0][1]);
  box.textContent="";
  box.appendChild(face);
  box.appendChild(line);
  for(var i=1;i<BEATS.length;i++){
    await pause(380);
    face.textContent=BEATS[i][0];
    line.textContent=BEATS[i][1];
  }
  await pause(240);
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
