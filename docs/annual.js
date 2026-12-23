/* Annual backtest page: strategy Main vs monthly DCA, one independent run per year. */
class AnnualPage extends Page {
  async load() {
    const data = await this.fetchJSON('./annual.json');
    this.stamp(data);
    const dca = new Map(data.strategies.DCA.map((s) => [s.key, s]));
    const years = data.strategies.Main.map((main) => ({ main, dca: dca.get(main.key) }));
    this.renderOverview(years, data.cumulative);
    this.html('annual-list', [...years].reverse().map((y) => this.yearCard(y, data.as_of_date)).join(''));
  }

  renderOverview(years, cumulative) {
    const average = (side) => years.reduce((sum, y) => sum + y[side].return_pct, 0) / years.length;
    const positive = (side) => years.filter((y) => y[side].return_pct > 0).length;
    const extreme = (side, pick) => {
      const y = years.reduce((a, b) => (pick(b[side].return_pct, a[side].return_pct) ? b : a));
      return `${y[side].label} ${Format.pct(y[side].return_pct)}`;
    };
    const row = (title, f) => `<tr><th>${title}</th><td>${f('main')}</td><td>${f('dca')}</td></tr>`;
    this.html('annual-overview', this.table(['指標', '策略 Main', '定期定額'], [
      row('平均年報酬率', (s) => Format.pct(average(s))),
      row('累積報酬率', (s) => Format.pct(cumulative[s === 'main' ? 'Main' : 'DCA'].return_pct)),
      row('正報酬年數', (s) => `${positive(s)} / ${years.length}`),
      row('最佳年度', (s) => extreme(s, (a, b) => a > b)),
      row('最差年度', (s) => extreme(s, (a, b) => a < b)),
    ]));
    const wins = years.filter((y) => y.main.return_pct > y.dca.return_pct).length;
    this.text('annual-verdict', `累積報酬率為 ${cumulative.Main.start_date} 起連續投入、不逐年歸零的結果。${years.length} 個年度中，策略 Main 有 ${wins} 年報酬率高於定期定額。`);
  }

  yearCard({ main, dca }, asOf) {
    const diff = main.return_pct - dca.return_pct;
    const ongoing = main.key === asOf.slice(0, 4) ? '（進行中）' : '';
    const value = (label, n, suffix = '') =>
      `<span class="year-value"><span class="k">${label}</span><span class="${Format.tone(n)}">${Format.pct(n)}${suffix}</span></span>`;
    return `<details class="annual-card">
      <summary>
        <span class="disclosure">▸</span>
        <div class="annual-label-block">
          <span class="annual-year">${main.label}</span>
          <span class="annual-sublabel">${main.start_date.slice(5)} ~ ${main.end_date.slice(5)}${ongoing}</span>
        </div>
        ${value('Main', main.return_pct)}
        ${value('定期定額', dca.return_pct)}
        ${value('差距', Math.round(diff * 100) / 100)}
      </summary>
      <div class="annual-detail two-col-panel">
        <div>${this.detail('策略 Main', main)}</div>
        <div>${this.detail('定期定額', dca)}</div>
      </div>
    </details>`;
  }

  detail(title, s) {
    const trades = s.trades.map((t) => `
      <li class="${SIGNAL_CLASS[t.action] || 'none'}">
        <span class="td-date">${t.date}</span>
        <span>${t.action_zh} @ ${Format.price(t.price)}${t.invested_amount > 0 ? `｜投入 ${Format.number(t.invested_amount)}` : ''}</span>
      </li>`).join('');
    return `${this.metrics(title, [
      ['本年入金', `${Format.number(s.total_deposits)}（${s.months_deposited} 個月）`],
      ['期末總資產', Format.number(s.end_total_assets)],
      ['本年損益', Format.currency(s.end_total_assets - s.total_deposits), Format.tone(s.end_total_assets - s.total_deposits)],
      ['期末資本池', Format.number(s.end_capital_pool)],
      ['期末持股市值', Format.number(s.end_market_value)],
      ['成本均價（還原）', s.end_avg_cost ? Format.price(s.end_avg_cost) : '-'],
    ])}
    <div class="metric-block"><h5>交易紀錄（${s.trades.length} 筆）</h5>
      ${trades ? `<ul class="year-trades">${trades}</ul>` : '<p class="muted small">本年沒有觸發交易。</p>'}</div>`;
  }
}

new AnnualPage().start();
