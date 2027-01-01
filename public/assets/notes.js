/* Journal interactions: content is usable without JS, no external runtime. */
(() => {
  const reduced=matchMedia('(prefers-reduced-motion: reduce)');
  const compact=matchMedia('(max-width:1160px)');
  const narrowToc=matchMedia('(max-width:740px)');
  const shortMenu=document.querySelector('.journal-menu');
  const toc=document.querySelector('.journal-toc');
  if(shortMenu){
    const summary=shortMenu.querySelector('summary');
    document.addEventListener('keydown',(e)=>{if(e.key==='Escape'&&shortMenu.open){shortMenu.open=false;summary.focus();}});
    document.addEventListener('click',(e)=>{if(shortMenu.open&&!shortMenu.contains(e.target))shortMenu.open=false;});
    compact.addEventListener('change',()=>{if(!compact.matches){const hadFocus=shortMenu.contains(document.activeElement);shortMenu.open=false;if(hadFocus)document.querySelector('.journal-page .brand')?.focus();}});
  }
  if(toc){
    const sync=()=>{const needsFocus=narrowToc.matches&&toc.contains(document.activeElement)&&document.activeElement!==toc.querySelector('summary');toc.open=!narrowToc.matches;if(needsFocus)toc.querySelector('summary').focus();};
    sync();narrowToc.addEventListener('change',sync);
  }
  // Preserve the original 112-cell data. Only highlight selected verdicts.
  const explanations={
    all:'Choose a verdict to see what it means. All 112 remain visible.',
    pass:'69 passed the static checks. This does not establish agent behaviour.',
    fail:'42 had static findings. A finding needs source verification; it is not a confirmed defect.',
    open:'1 scan was incomplete. Missing scan evidence is not a pass.'
  };
  for(const figure of document.querySelectorAll('.benchmark-proof')){
    const grid=figure.querySelector('.proof-grid'),legend=figure.querySelector('.proof-legend');
    if(!grid||!legend)continue;
    const entries=[...legend.children],keys=['pass','fail','open'];
    if(entries.length!==3)continue;
    const tiles=[...grid.children],expected=[69,42,1];
    if(tiles.length!==112||keys.some((k,i)=>tiles.filter(el=>el.classList.contains('is-'+k)).length!==expected[i]))continue;
    const bar=document.createElement('div');bar.className='proof-inspect';
    const output=document.createElement('output');output.setAttribute('aria-live','polite');output.textContent=explanations.all;
    const reset=document.createElement('button');reset.type='button';reset.className='proof-reset';reset.textContent='All 112';reset.setAttribute('aria-label','Show all 112 verdicts');
    legend.setAttribute('role','group');legend.setAttribute('aria-label','Highlight static benchmark verdicts');
    const buttons=entries.map((entry,i)=>{
      const btn=document.createElement('button');btn.type='button';btn.innerHTML=entry.innerHTML;btn.dataset.verdict=keys[i];
      btn.setAttribute('aria-pressed','false');btn.setAttribute('aria-label','Highlight '+expected[i]+' '+['passed verdicts','failed verdicts','incomplete verdict'][i]);
      for(const i of btn.querySelectorAll('i'))i.setAttribute('aria-hidden','true');
      entry.replaceWith(btn);return btn;
    });
    let current='all';
    const choose=(key)=>{
      current=key;
      for(const el of tiles)el.classList.toggle('is-muted',key!=='all'&&!el.classList.contains('is-'+key));
      for(const button of buttons)button.setAttribute('aria-pressed',String(button.dataset.verdict===key));
      reset.setAttribute('aria-pressed',String(key==='all'));output.textContent=explanations[key];
    };
    buttons.forEach(btn=>btn.addEventListener('click',()=>choose(current===btn.dataset.verdict?'all':btn.dataset.verdict)));
    reset.addEventListener('click',()=>choose('all'));
    bar.append(output,reset);legend.after(bar);choose('all');
  }
  for(const wrap of document.querySelectorAll('.journal-copy-wrap')){
    const btn=wrap.querySelector('button'),code=wrap.querySelector('code'),status=wrap.querySelector('[role=status]'),label=btn?.querySelector('span');
    if(!btn||!code||!status||!label)continue;
    btn.hidden=false;let timer;
    const done=(copied)=>{
      clearTimeout(timer);btn.dataset.copied=String(copied);label.textContent=copied?'Copied':'Selected';
      status.textContent=copied?'Install command copied.':'Clipboard unavailable. The command is selected; copy it manually.';
      timer=setTimeout(()=>{btn.dataset.copied='false';label.textContent='Copy';status.textContent='';},1800);
    };
    const select=()=>{const range=document.createRange();range.selectNodeContents(code);const selection=window.getSelection();if(selection){selection.removeAllRanges();selection.addRange(range);done(false);}else{status.textContent='Clipboard unavailable. Copy the visible command manually.';}};
    btn.addEventListener('click',()=>{
      if(navigator.clipboard?.writeText)navigator.clipboard.writeText(code.textContent).then(()=>done(true),select);
      else select();
    });
  }
  const progress=document.querySelector('.reading-progress');
  if(!progress)return;
  const sections=[...document.querySelectorAll('.story-body h2[id]')];
  const tocLinks=[...document.querySelectorAll('.journal-toc nav a')];
  for(const link of tocLinks){
    link.addEventListener('click',(e)=>{
      if(e.metaKey||e.ctrlKey||e.altKey||e.shiftKey)return;
      const target=document.getElementById(link.hash.slice(1));if(!target)return;
      if(narrowToc.matches)toc.open=false;
      // Keyboard jumps immediately; no animated keyboard action or focus left in a closed disclosure.
      e.preventDefault();
      if(location.hash!==link.hash)history.pushState(null,'',link.hash);
      target.focus({preventScroll:true});
      target.scrollIntoView({block:'start',behavior:!reduced.matches&&e.detail>0?'smooth':'instant'});
      schedule();
    });
  }
  let queued=false;
  const paint=()=>{
    queued=false;const root=document.documentElement;
    const max=Math.max(1,root.scrollHeight-innerHeight);
    progress.style.setProperty('--journal-progress',Math.min(1,Math.max(0,scrollY/max)));
    let active=null;
    for(const section of sections)if(section.getBoundingClientRect().top<=Math.max(101,innerHeight*.24))active=section.id;
    for(const a of tocLinks){if(a.hash==='#'+active)a.setAttribute('aria-current','location');else a.removeAttribute('aria-current');}
  };
  const schedule=()=>{if(!queued){queued=true;requestAnimationFrame(paint);}};
  addEventListener('scroll',schedule,{passive:true});addEventListener('resize',schedule);addEventListener('hashchange',schedule);paint();
})();
