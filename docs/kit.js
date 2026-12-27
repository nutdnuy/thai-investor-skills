// Keep published bookmarks to the original read-only walkthrough working.
function legacyRoute() {
  if (['#webull', '#demo', '#csv', '#cli', '#cloud'].includes(location.hash)) {
    location.replace('review.html' + location.hash);
  }
}
legacyRoute();
window.addEventListener('hashchange', legacyRoute);

const buttons = document.querySelectorAll('[data-client]');
const labels = new Map();
const timers = new Map();
function clearFeedback(button) {
  clearTimeout(timers.get(button));
  button.removeAttribute('data-state');
  button.querySelector('span').textContent = labels.get(button);
}

function selectClient(client) {
  const claude = client === 'claude';
  buttons.forEach(button => button.setAttribute('aria-pressed', button.dataset.client === client));
  document.querySelectorAll('.app').forEach(node => node.textContent = claude ? 'Claude Code' : 'Codex');
  document.querySelectorAll('.target').forEach(node => node.textContent = claude ? '.claude/skills/' : '.agents/skills/');
  document.querySelectorAll('.prefix').forEach(node => node.textContent = claude ? '/' : '$');
  for (const button of labels.keys()) clearFeedback(button);
}

document.querySelectorAll('.clients').forEach(group => group.hidden = false);
buttons.forEach(button => button.addEventListener('click', () => selectClient(button.dataset.client)));

document.querySelectorAll('.copy').forEach(button => {
  button.hidden = false;
  const status = button.querySelector('span');
  labels.set(button, status.textContent);
  button.addEventListener('click', async () => {
    const prompt = button.previousElementSibling;
    const text = prompt.textContent;
    clearFeedback(button);
    if (button.hasAttribute('aria-busy')) return;
    button.setAttribute('aria-busy', 'true');
    try {
      await navigator.clipboard.writeText(text);
      if (prompt.textContent !== text) return;
      button.dataset.state = 'success';
      status.textContent = 'คัดลอกแล้ว';
      timers.set(button, setTimeout(() => clearFeedback(button), 2000));
    } catch {
      if (prompt.textContent !== text) return;
      button.dataset.state = 'error';
      const selection = window.getSelection();
      const range = document.createRange();
      range.selectNodeContents(prompt);
      selection.removeAllRanges();
      selection.addRange(range);
      status.textContent = 'กดคัดลอกเอง';
      timers.set(button, setTimeout(() => clearFeedback(button), 4000));
    } finally {
      button.removeAttribute("aria-busy");
    }
  });
});

const picker = document.querySelector('#providers');
const tabs = [...picker.querySelectorAll('button')];
const panels = tabs.map(tab => document.getElementById(tab.getAttribute('aria-controls')));
picker.setAttribute('role', 'tablist');
picker.setAttribute('aria-orientation', 'horizontal');
const mobile = document.querySelector('#provider');
tabs.forEach(tab => mobile.add(new Option(tab.querySelector('span').firstChild.textContent)));
mobile.addEventListener('change', () => choose(mobile.selectedIndex));
function showExample(index) {
  mobile.selectedIndex = index;
  tabs.forEach((tab, i) => {
    tab.setAttribute('aria-selected', i === index);
    tab.tabIndex = i === index ? 0 : -1;
    panels[i].hidden = i !== index;
  });
}
function syncExample() {
  const i = panels.findIndex(panel => '#' + panel.id === location.hash);
  if (i >= 0) {
    showExample(i);
    document.getElementById('examples').scrollIntoView();
  }
}
function choose(index) {
  showExample(index);
  history.replaceState(null, '', '#' + panels[index].id);
}
tabs.forEach((tab, i) => {
  tab.setAttribute('role', 'tab');
  panels[i].setAttribute('role', 'tabpanel');
  panels[i].setAttribute('aria-labelledby', tab.id);
  panels[i].tabIndex = 0;
  tab.addEventListener('click', () => choose(i));
  tab.addEventListener('keydown', event => {
    const next = (i + 1) % tabs.length;
    const prev = (i + tabs.length - 1) % tabs.length;
    const keys = {Home: 0, End: tabs.length - 1, ArrowDown: next, ArrowUp: prev,
                  ArrowLeft: prev, ArrowRight: next};
    if (!Object.hasOwn(keys, event.key)) return;
    event.preventDefault();
    choose(keys[event.key]);
    tabs[keys[event.key]].focus();
  });
});

const narrow = window.matchMedia('(max-width: 759px)');
function orient() {
  picker.hidden = narrow.matches;
  mobile.parentElement.hidden = !narrow.matches;
  panels.forEach(panel => panel.setAttribute('role', narrow.matches ? 'region' : 'tabpanel'));
}
narrow.addEventListener('change', orient);
orient();
showExample(0);
syncExample();
window.addEventListener('hashchange', syncExample);
