/* Signal page: price chart + today's order and live simulation of strategy Main. */
class SignalPage extends Page {
  async load() {
    const [status, live, dca, history] = await Promise.all(
      ['./latest_main.json', './live_trades_main.json', './live_trades_dca.json', './history.json']
        .map((u) => this.fetchJSON(u)));
    this.renderStatus(status);
    this.text('live-header-line', `啟動日：${live.live_start_date}｜資料截至：${live.as_of_date}｜每月入金相同`);
    this.renderLive('main', live);
    this.renderLive('dca', dca);
    this.setupChart(history.segments || []);
  }

  renderStatus(data) {
    const [, main, sub] = (data.signal_zh || '-').match(/^(.+?)(（.+）)\s*$/) || [null, data.signal_zh || '-', ''];
    this.html('signal-text', `<span class="signal-main">${main}</span>${sub ? `<span class="signal-sub">${sub}</span>` : ''}`);
    const signalClass = SIGNAL_CLASS[data.signal];
    if (signalClass) this.el('signal-text').classList.add(signalClass);

    this.text('position-text', data.position_zh);
    if (data.position !== 'CASH') this.el('position-text').classList.add(data.position.toLowerCase());
    this.text('pending-note', data.pending_note || '');
    this.text('trail-status', data.trail_status_zh || '');
    this.html('next-actions', this.nextActions(data.next_actions));

    this.text('close-label', `${data.date.slice(5)} 收盤`);
    for (const key of ['close', 'ma5', 'ma20', 'ma60']) this.text(`${key}-value`, Format.price(data[key]));
    this.text('date-line', `資料日期：${data.date}`);
    this.text('updated-line', `最後更新：${Format.dateTime(data.updated_at)}`);
  }

  nextActions(actions) {
    if (!actions || !actions.length) {
      return '<div class="empty-placeholder">目前沒有價位落在明日合理漲跌範圍內，暫無需留意的操作</div>';
    }
    return `<ul class="next-actions-list">${actions.map((a) => `
      <li class="next-action-item ${SIGNAL_CLASS[a.action] || 'none'}">
        <div class="next-action-head">
          <span class="next-action-badge">${a.action_zh}</span>
          <span class="next-action-condition">${a.condition_zh}</span>
        </div>
        ${typeof a.trigger_price === 'number' ? `<div class="next-action-price">觸發價位 <strong>${Format.price(a.trigger_price)}</strong>${typeof a.amount === 'number' ? `｜預估投入 ${Format.number(a.amount)}` : ''}</div>` : ''}
        ${a.price_note ? `<div class="next-action-note">${a.price_note}</div>` : ''}
      </li>`).join('')}</ul>`;
  }

  renderLive(prefix, data) {
    const { summary = {}, trades = [], rounds = [], current_round: current } = data;
    const pnl = summary.total_assets - summary.total_deposits;

    this.html(`${prefix}-summary`, [
      ['累積入金', Format.number(summary.total_deposits)],
      ['目前總資產', Format.number(summary.total_assets)],
      ['總損益', Format.currency(pnl), Format.tone(pnl)],
      ['報酬率', Format.pct(summary.total_deposits ? (pnl / summary.total_deposits) * 100 : 0), Format.tone(pnl)],
    ].map(([k, v, tone = '']) => `<div class="summary-item"><div class="summary-label">${k}</div><div class="summary-value ${tone}">${v}</div></div>`).join(''));

    this.html(`${prefix}-current`, current ? `
      <div>進場日：<strong>${current.entry_date || '-'}</strong></div>
      <div>成本均價：<strong>${Format.price(current.avg_cost)}</strong></div>
      <div>累積投入：<strong>${Format.number(current.total_invested)}</strong></div>
      <div>當前市值：<strong>${Format.number(current.market_value)}<span class="pnl-inline ${Format.tone(current.current_pnl)}">（${Format.currency(current.current_pnl)} / ${Format.pct(current.current_pnl_pct)}）</span></strong></div>`
      : '<div class="empty-placeholder">空手中｜等待觸發訊號</div>');

    const exits = new Map(rounds.map((r) => [r.exit_date, r]));
    this.html(`${prefix}-trades`, trades.length ? trades.map((t) => {
      const round = t.action === 'SELL_ALL' && exits.get(t.date);
      const extra = round ? ` · <span class="${Format.tone(round.pnl)}">損益 ${Format.currency(round.pnl)}（${Format.pct(round.pnl_pct)}）</span>` : '';
      return `<li class="trade-item ${SIGNAL_CLASS[t.action] || 'none'}">
        <div class="trade-date">${t.date}</div>
        <div class="trade-action">${t.action_zh}${extra}</div>
        <div class="trade-price">@ ${Format.price(t.price)}</div>
      </li>`;
    }).join('') : '<li class="empty-placeholder">尚未觸發任何交易</li>');

    this.html(`${prefix}-rounds`, rounds.length ? rounds.map((r) => `
      <li class="round-item ${r.pnl > 0 ? 'win' : 'loss'}">
        <div><strong>${r.entry_date} → ${r.exit_date}</strong>（持有 ${r.days_held} 天）</div>
        <div>投入 ${Format.number(r.total_invested)}｜出場 ${Format.number(r.total_proceeds)}</div>
        <div>損益 <strong>${Format.currency(r.pnl)}（${Format.pct(r.pnl_pct)}）</strong></div>
      </li>`).join('') : '<li class="empty-placeholder">尚無完成輪次</li>');
  }

  setupChart(segments) {
    if (!segments.length) return;
    let index = segments.length - 1;
    const show = () => {
      const seg = segments[index];
      this.text('chart-title', seg.label);
      this.text('chart-range', `${seg.start_date} ~ ${seg.end_date}（${seg.count} 個交易日）`);
      this.el('chart-prev').disabled = index === 0;
      this.el('chart-next').disabled = index === segments.length - 1;
      this.drawPrice(seg.series);
    };
    this.el('chart-prev').addEventListener('click', () => { if (index > 0) { index -= 1; show(); } });
    this.el('chart-next').addEventListener('click', () => { if (index < segments.length - 1) { index += 1; show(); } });
    show();
  }

  drawPrice(series) {
    const c = Chart2D.colors();
    const line = (label, key, color, width, axis = 'y') =>
      Chart2D.line(label, series.map((p) => p[key]), color, width, { yAxisID: axis, spanGaps: true });
    Chart2D.draw(this.el('price-chart'), 'line', series.map((p) => p.date.slice(5).replace('-', '/')), [
      line('收盤價', 'close', c.close, 1.6),
      line('MA5', 'ma5', '#f97316', 1),
      line('MA20', 'ma20', '#2563eb', 1),
      line('MA60', 'ma60', '#a855f7', 1),
      line('漲跌幅', 'change_pct', 'rgba(107, 114, 128, 0.55)', 0.8, 'y1'),
    ], {
      x: { ticks: { maxTicksLimit: 8 } },
      y: { title: { display: true, text: '價格 (TWD)' } },
      scales: { y1: { position: 'right', ticks: { callback: (v) => `${v}%` }, grid: { drawOnChartArea: false }, title: { display: true, text: '漲跌幅 (%)' } } },
    });
  }
}

new SignalPage().start();
