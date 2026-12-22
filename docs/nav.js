/* Builds the hamburger menu shared by every per-target page. */
(function () {
  const PAGES = [
    ['../index.html', '⇦ 切換標的物'],
    ['./index.html', '首頁 · 訊號監控'],
    ['./annual.html', '主策略年度回測投報率'],
    ['./comparison.html', '各策略回測對照'],
    ['./dca.html', '持續投入 · 大盤比較'],
  ];
  const btn = document.getElementById('hamburger');
  const menu = document.getElementById('menu');
  if (!btn || !menu) return;

  const current = window.location.pathname.split('/').pop() || 'index.html';
  const here = current.endsWith('.html') ? current : 'index.html';
  menu.innerHTML = PAGES.map(([href, title]) =>
    `<a href="${href}" class="menu-item${href === `./${here}` ? ' current' : ''}">${title}</a>`).join('');

  const toggle = (open) => {
    menu.hidden = !open;
    btn.classList.toggle('open', open);
    btn.setAttribute('aria-expanded', String(open));
  };
  toggle(false);
  btn.addEventListener('click', (e) => { e.stopPropagation(); toggle(menu.hidden); });
  document.addEventListener('click', (e) => { if (!menu.hidden && !menu.contains(e.target)) toggle(false); });
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape') toggle(false); });
})();
