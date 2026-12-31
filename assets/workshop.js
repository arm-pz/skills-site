// The links, examples and complete catalog remain available without scripting.
(() => {
  const page = document.body.dataset.workshop;
  const nav = document.querySelector('.nav #sections');
  const button = (label) => {
    const el = document.createElement('button');
    el.type = 'button';
    el.textContent = label;
    return el;
  };

  if (nav) {
    const toggle = button('Menu');
    toggle.className = 'menu-switch';
    toggle.setAttribute('aria-controls', nav.id);
    const setOpen = (open) => {
      toggle.setAttribute('aria-expanded', String(open));
      toggle.textContent = open ? 'Close' : 'Menu';
    };
    setOpen(false);
    nav.before(toggle);
    toggle.onclick = () => setOpen(toggle.getAttribute('aria-expanded') !== 'true');
    nav.addEventListener('click', () => setOpen(false));
    document.addEventListener('keydown', event => {
      if (event.key === 'Escape' && toggle.getAttribute('aria-expanded') === 'true') {
        setOpen(false);
        toggle.focus();
      }
    });
  }

  if (page === 'checks') {
    const picker = document.querySelector('.picker');
    const receipt = document.createElement('div');
    receipt.className = 'receipt';
    receipt.setAttribute('aria-live', 'polite');
    const choices = [];
    for (const link of picker.querySelectorAll('li a')) {
      const sample = Array.from(document.querySelectorAll('.toolgrid .tool'))
        .find(tool => tool.href === link.href)?.querySelector('.demo');
      if (!sample) continue;
      const preview = button('');
      preview.append(...link.cloneNode(true).childNodes);
      const action = link.cloneNode(false);
      action.textContent = 'Open ' + link.querySelector('span').textContent;
      action.className = 'btn';
      preview.onclick = () => {
        choices.forEach(item => item.setAttribute('aria-pressed', String(item === preview)));
        receipt.replaceChildren(sample.cloneNode(true), action);
      };
      choices.push(preview);
      link.replaceWith(preview);
    }
    if (choices.length) {
      picker.after(receipt);
      choices[0].click();
    }
  }

  if (page === 'skills') {
    const query = document.querySelector('#q');
    // Category links remain anchors. Keep local searches out of URL history.
    const jump = document.querySelector('.jump');
    const select = document.createElement('select');
    select.setAttribute('aria-label', 'Jump to skill category');
    select.add(new Option('Categories', ''));
    for (const link of jump.querySelectorAll('a')) {
      select.add(new Option(link.textContent, link.hash));
    }
    const clear = () => {
      query.value = '';
      query.dispatchEvent(new Event('input'));
    };
    select.onchange = () => {
      if (!select.value) return;
      clear();
      const target = select.value;
      if (location.hash === target) document.querySelector(target).scrollIntoView();
      else location.hash = target;
      select.selectedIndex = 0;
    };
    jump.addEventListener('click', event => {
      if (event.target.closest('a')) clear();
    });
    jump.before(select);
  }

  if (page === 'mcp') {
    const table = document.querySelector('.doc-table');
    const input = document.createElement('input');
    input.type = 'search';
    input.placeholder = 'Filter tools by name, input or result';
    input.setAttribute('aria-label', input.placeholder);
    const count = document.createElement('p');
    count.setAttribute('role', 'status');
    table.parentElement.before(input, count);
    input.oninput = () => {
      let matches = 0;
      for (const row of table.querySelectorAll('tbody tr')) {
        row.hidden = !row.textContent.toLowerCase().includes(input.value.trim().toLowerCase());
        if (!row.hidden) matches++;
      }
      count.textContent = input.value ? matches + ' matching tools' : '';
    };
  }
})();