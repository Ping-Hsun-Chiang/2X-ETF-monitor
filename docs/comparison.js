/* Strategy comparison page: rules, then results, then drill-down into one strategy and year. */
const STRATEGY_COLORS = {
  Main: '#059669', DCA: '#111827', I: '#2563eb', 'I+': '#0891b2',
  II: '#a855f7', III: '#ea580c', 'III+': '#b45309', IV: '#64748b', V: '#dc2626',
};

class ComparisonPage extends Page {
  async load() {
    this.data = await this.fetchJSON('./comparison.json');
    this.keys = this.data.strategies.map((s) => s.key);
    this.years = this.data.years.map(String);
    this.stamp(this.data);
    this.renderRules();
    this.renderReturns();
    this.setupEquity();
    this.renderActivity();
    this.setupDetail();
  }

  key(k) { return `<span class="strategy-tag" style="color: ${STRATEGY_COLORS[k]};">${k === 'DCA' ? '定期定額' : k}</span>`; }

  label(k) { return this.data.strategies.find((s) => s.key === k).label; }

  renderRules() {
    const all = this.data.strategies;
    const families = ['比較基準', '均線類', '單日跌幅類'];
    const row = (s) => {
      const base = all.find((x) => x.key === s.variant_of);
      const cell = (field) => (base && base[field] !== s[field]
        ? `<td class="differs"><span class="diff-badge">與 ${base.key} 不同</span>${s[field]}</td>`
        : `<td>${s[field]}</td>`);
      return `<tr class="${s.key === 'Main' ? 'main-row' : ''}">
        <th>${this.key(s.key)}</th>${['entry', 'add', 'exit', 'fill'].map(cell).join('')}</tr>`;
    };
    const rows = families.flatMap((family) => [
      `<tr class="group-row"><th colspan="5">${family}</th></tr>`,
      ...all.filter((s) => s.family === family).map(row),
    ]);
    this.html('rules', this.table(['策略', '進場', '加碼', '出場', '成交'], rows, { cls: 'rules-table' }));
  }

  renderReturns() {
    const { pivot } = this.data;
    const cells = (values) => {
      const best = Math.max(...values);
      const worst = Math.min(...values);
      return values.map((v) => `<td class="${Format.tone(v)}${v === best ? ' best' : v === worst ? ' worst' : ''}">${Format.pct(v)}</td>`).join('');
    };
    const rows = this.years.map((y) => `<tr><th>${y}</th>${cells(this.keys.map((k) => pivot[y][k]))}</tr>`);
    const averages = this.keys.map((k) => this.years.reduce((sum, y) => sum + pivot[y][k], 0) / this.years.length);
    this.html('returns', this.table(['年份', ...this.keys.map((k) => this.key(k))], rows,
      { foot: `<tr class="avg-row"><th>平均</th>${cells(averages)}</tr>` }));

    Chart2D.draw(this.el('return-chart'), 'bar', this.years,
      this.keys.map((k) => ({ label: this.label(k), data: this.years.map((y) => pivot[y][k]), backgroundColor: STRATEGY_COLORS[k] })),
      { y: { ticks: { callback: (v) => `${v}%` } }, label: (ctx) => `${ctx.dataset.label}: ${Format.pct(ctx.parsed.y)}` });
  }

  setupEquity() {
    let index = this.years.length - 1;
    const show = () => {
      const year = this.years[index];
      const results = this.data.results[year];
      const dates = results[this.keys[0]].daily.map((d) => d.date);
      this.text('equity-title', `${year} 資本淨值走勢`);
      this.text('equity-range', `${dates[0]} ~ ${dates[dates.length - 1]}（${dates.length} 個交易日）`);
      this.el('equity-prev').disabled = index === 0;
      this.el('equity-next').disabled = index === this.years.length - 1;
      Chart2D.draw(this.el('equity-chart'), 'line', dates.map((d) => d.slice(5).replace('-', '/')),
        this.keys.map((k) => Chart2D.line(this.label(k), results[k].daily.map((d) => d.total_assets),
          STRATEGY_COLORS[k], k === 'Main' ? 3 : 1.2)),
        { x: { ticks: { maxTicksLimit: 8 } }, label: (ctx) => `${ctx.dataset.label}: ${Format.number(ctx.parsed.y)}` });
    };
    this.el('equity-prev').addEventListener('click', () => { if (index > 0) { index -= 1; show(); } });
    this.el('equity-next').addEventListener('click', () => { if (index < this.years.length - 1) { index += 1; show(); } });
    show();
  }

  renderActivity() {
    const cell = (buys, sells) => `<td class="activity-cell"><span class="buy-count">${buys}</span><span class="cell-sep">/</span><span class="sell-count">${sells}</span></td>`;
    const rows = this.years.map((y) => `<tr><th>${y}</th>${this.keys.map((k) => {
      const r = this.data.results[y][k];
      return cell(r.num_buys, r.num_sells);
    }).join('')}</tr>`);
    const total = (k, field) => this.years.reduce((sum, y) => sum + this.data.results[y][k][field], 0);
    this.html('activity', this.table(['年份', ...this.keys.map((k) => this.key(k))], rows,
      { foot: `<tr class="avg-row"><th>總計</th>${this.keys.map((k) => cell(total(k, 'num_buys'), total(k, 'num_sells'))).join('')}</tr>` }));
  }

  setupDetail() {
    const year = this.el('detail-year');
    const strategy = this.el('detail-strategy');
    year.innerHTML = this.years.map((y) => `<option>${y}</option>`).join('');
    strategy.innerHTML = this.keys.map((k) => `<option value="${k}">${this.label(k)}</option>`).join('');
    year.value = this.years[this.years.length - 1];
    strategy.value = 'Main';
    const show = () => this.renderDetail(year.value, strategy.value);
    year.addEventListener('change', show);
    strategy.addEventListener('change', show);
    show();
  }

  renderDetail(year, key) {
    const r = this.data.results[year][key];
    const gain = r.end_total_assets - r.total_deposits;
    this.html('detail-summary', this.metrics('本年成果', [
      ['本年入金', Format.number(r.total_deposits)],
      ['期末總資產', Format.number(r.end_total_assets)],
      ['本年損益', Format.currency(gain), Format.tone(gain)],
      ['報酬率', Format.pct(r.return_pct), Format.tone(r.return_pct)],
      ['買進 / 賣出次數', `${r.num_buys} / ${r.num_sells}`],
      ['期末資本池', Format.number(r.end_capital_pool)],
      ['期末持股市值', Format.number(r.end_market_value)],
      ['成本均價（還原）', r.end_avg_cost ? Format.price(r.end_avg_cost) : '-'],
    ]));
    this.html('detail-trades', r.trades.length ? r.trades.map((t) => `
      <li class="trade-item ${SIGNAL_CLASS[t.action] || 'none'}">
        <div class="trade-date">${t.date}</div>
        <div class="trade-action">${t.action_zh}${t.invested_amount > 0 ? `｜投入 ${Format.number(t.invested_amount)}` : t.invested_amount < 0 ? `｜收回 ${Format.number(-t.invested_amount)}` : ''}</div>
        <div class="trade-price">@ ${Format.price(t.price)}</div>
      </li>`).join('') : '<li class="empty-placeholder">本年沒有觸發交易</li>');
    this.html('detail-rounds', r.rounds.length ? r.rounds.map((x) => `
      <li class="round-item ${x.pnl > 0 ? 'win' : 'loss'}">
        <div><strong>${x.entry_date} → ${x.exit_date}</strong>（持有 ${x.days_held} 天）</div>
        <div>投入 ${Format.number(x.total_invested)}｜出場 ${Format.number(x.total_proceeds)}</div>
        <div>損益 <strong>${Format.currency(x.pnl)}（${Format.pct(x.pnl_pct)}）</strong></div>
      </li>`).join('') : '<li class="empty-placeholder">本年沒有完成輪次</li>');
  }
}

new ComparisonPage().start();
