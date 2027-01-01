/* Enhancements only: content and anchors work without JS. */
(() => {
  const progress = document.querySelector('.reading-progress');
  const nav = document.querySelector('.journal-toc');
  const sections = [...document.querySelectorAll('.story-body h2[id]')];
  const tocLinks = [...document.querySelectorAll('.journal-toc nav a')];
  if (nav && matchMedia('(max-width:740px)').matches) nav.open = false;
  if (!progress) return;
  let queued=false;
  const paint=()=>{
    queued=false;
    const root=document.documentElement;
    const max=Math.max(1,root.scrollHeight-innerHeight);
    progress.style.setProperty('--journal-progress',Math.min(1,Math.max(0,scrollY/max)));
    let active=null;
    for(const section of sections) if(section.getBoundingClientRect().top <= Math.max(135,innerHeight*.24)) active=section.id;
    for (const a of tocLinks) {
      if(a.hash==='#'+active)a.setAttribute('aria-current','location');else a.removeAttribute('aria-current');
    }
  };
  const schedule=()=>{if(!queued){queued=true;requestAnimationFrame(paint)}};
  addEventListener('scroll',schedule,{passive:true});addEventListener('resize',schedule);paint();
})();
