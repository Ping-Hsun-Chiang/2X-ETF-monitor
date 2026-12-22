/* Shared helpers for every page: formatting, data loading, chart styling. */
const SIGNAL_CLASS = { BUY_TRANCHE_1: 'buy', BUY_TRANCHE_2: 'buy', ALERT_MA60: 'alert', SELL_ALL: 'sell' };

class Format {
  static price(n) { return typeof n === 'number' ? n.toFixed(2) : '-'; }
  static number(n) {
    return typeof n === 'number' ? Math.round(n).toLocaleString('en-US') : '-';
  }
  static currency(n) {
    if (typeof n !== 'number') return '-';
    return (n > 0 ? '+' : '') + Format.number(n);
  }
  static pct(n) {
    return typeof n === 'number' ? `${n > 0 ? '+' : ''}${n.toFixed(2)}%` : '-';
  }
  static tone(n) { return n > 0 ? 'pos' : n < 0 ? 'neg' : 'zero'; }
  static dateTime(iso) {
    if (!iso) return '-';
    const d = new Date(iso);
    const pad = (v) => String(v).padStart(2, '0');
    return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}（本地時間）`;
  }
}

/* Base class: subclasses implement load(); start() runs it once the DOM is ready. */
class Page {
  start() {
    const run = () => this.load().catch((err) => this.fail(err));
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', run);
    else run();
  }

  async fetchJSON(url) {
    const resp = await fetch(`${url}?t=${Date.now()}`, { cache: 'no-store' });
    if (!resp.ok) throw new Error(`HTTP ${resp.status} on ${url}`);
    return resp.json();
  }

  el(id) { return document.getElementById(id); }
  html(id, content) { const node = this.el(id); if (node) node.innerHTML = content; }
  text(id, content) { const node = this.el(id); if (node) node.textContent = content; }

  stamp(data) {
    this.text('as-of-line', `資料截至 ${data.as_of_date}（每個交易日收盤後更新）`);
    this.text('updated-line', `最後更新：${Format.dateTime(data.updated_at)}`);
  }

  fail(err) {
    console.error(err);
    this.html('error-banner', `資料載入失敗：${err.message}`);
    const banner = this.el('error-banner');
    if (banner) banner.hidden = false;
  }

  table(head, rows, { cls = '', foot = '' } = {}) {
    return `<table class="pivot-table ${cls}">
      <thead><tr>${head.map((h) => `<th>${h}</th>`).join('')}</tr></thead>
      <tbody>${rows.join('')}</tbody>${foot ? `<tfoot>${foot}</tfoot>` : ''}
    </table>`;
  }

  metrics(title, pairs) {
    return `<div class="metric-block"><h5>${title}</h5><dl class="metric-list">
      ${pairs.map(([k, v, cls = '']) => `<div><dt>${k}</dt><dd class="${cls}">${v}</dd></div>`).join('')}
    </dl></div>`;
  }
}

class Chart2D {
  static colors() {
    const styles = getComputedStyle(document.documentElement);
    const read = (name, fallback) => styles.getPropertyValue(name).trim() || fallback;
    return {
      close: read('--text', '#111827'),
      grid: read('--border', '#e5e7eb'),
      text: read('--text-muted', '#6b7280'),
    };
  }

  static line(label, data, color, width = 1.6, extra = {}) {
    return { label, data, borderColor: color, backgroundColor: color, borderWidth: width, pointRadius: 0, tension: 0, ...extra };
  }

  /* Draws on a canvas, replacing any chart already there. */
  static draw(canvas, type, labels, datasets, { y = {}, scales = {}, x = {}, label } = {}) {
    if (!canvas || typeof Chart === 'undefined') return;
    const previous = Chart.getChart(canvas);
    if (previous) previous.destroy();
    const c = Chart2D.colors();
    const axis = (extra = {}) => ({ ...extra, ticks: { color: c.text, ...(extra.ticks || {}) }, grid: { color: c.grid, ...(extra.grid || {}) } });
    new Chart(canvas, {
      type,
      data: { labels, datasets },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        interaction: { mode: 'index', intersect: false },
        plugins: {
          legend: { position: 'top', labels: { color: c.text, boxWidth: 12 } },
          tooltip: label ? { callbacks: { label } } : {},
        },
        scales: { x: axis(x), y: axis(y), ...Object.fromEntries(Object.entries(scales).map(([k, v]) => [k, axis(v)])) },
      },
    });
  }
}
