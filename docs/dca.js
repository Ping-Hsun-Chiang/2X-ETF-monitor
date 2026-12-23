/* Long-run "keep investing" page. Scenarios are shown in the same order in every section. */
const DCA_COLORS = { A: '#64748b', B: '#059669', C: '#2563eb', D: '#0891b2', E: '#ea580c', F: '#b45309' };
const DCA_GROUPS = { benchmark: '比較基準：定期定額', main: '主策略', other: '其他策略' };

class DcaPage extends Page {
  async load() {
    const data = await this.fetchJSON('./dca_comparison.json');
    this.scenarios = data.scenarios;
    this.stamp(data);
    this.text('dca-subtitle', `從 ${data.start_date.slice(0, 7)} 起，每月月初投入 ${Format.number(data.monthly_deposit)}`);
    this.renderCards();
    this.renderResults();
    this.renderChart();
    this.renderPositions();
  }

  key(s) { return `<span class="strategy-tag" style="color: ${DCA_COLORS[s.key]};">${s.key}</span>`; }

  renderCards() {
    const card = (s) => `
      <div class="scenario-card" style="border-top: 4px solid ${DCA_COLORS[s.key]};">
        <div class="scenario-head">${this.key(s)} <span class="scenario-name">${s.name}</span></div>
        <ul class="scenario-desc">${s.description.map((line) => `<li>${line.replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')}</li>`).join('')}</ul>
      </div>`;
    this.html('dca-cards', Object.entries(DCA_GROUPS).map(([group, title]) => `
      <h3 class="group-title">${title}</h3>
      <div class="dca-cards">${this.scenarios.filter((s) => s.group === group).map(card).join('')}</div>`).join(''));
  }

  renderResults() {
    const rows = this.scenarios.map((s) => {
      const gain = s.end_total_assets - s.total_deposits;
      return `<tr class="${s.group === 'main' ? 'main-row' : ''}">
        <th>${this.key(s)}</th><td class="scenario-name-cell">${s.name}</td>
        <td>${Format.number(s.total_deposits)}</td><td>${Format.number(s.end_total_assets)}</td>
        <td class="${Format.tone(gain)}">${Format.currency(gain)}</td>
        <td class="${Format.tone(s.return_pct)}"><strong>${Format.pct(s.return_pct)}</strong></td>
      </tr>`;
    });
    this.html('dca-results', this.table(['方案', '名稱', '累積入金', '期末總資產', '損益', '報酬率'], rows, { cls: 'dca-summary-table' }));
  }

  renderChart() {
    const dates = this.scenarios[0].daily.map((p) => p.date);
    Chart2D.draw(this.el('dca-chart'), 'line', dates.map((d) => d.slice(0, 7)),
      this.scenarios.map((s) => {
        const byDate = new Map(s.daily.map((p) => [p.date, p.total_assets]));
        return Chart2D.line(`${s.key} · ${s.name}`, dates.map((d) => byDate.get(d)), DCA_COLORS[s.key],
          s.group === 'main' ? 3 : 1.2, { spanGaps: true });
      }),
      {
        x: { ticks: { maxTicksLimit: 12, maxRotation: 0 } },
        y: { ticks: { callback: (v) => (v >= 1e6 ? `${(v / 1e6).toFixed(1)}M` : `${Math.round(v / 1e3)}K`) } },
        label: (ctx) => `${ctx.dataset.label}: ${Format.number(ctx.parsed.y)}`,
      });
  }

  renderPositions() {
    const rows = this.scenarios.map((s) => `
      <tr class="${s.group === 'main' ? 'main-row' : ''}">
        <th>${this.key(s)}</th>
        <td>${Format.price(s.end_close)}</td>
        <td>${(s.end_shares || 0).toFixed(2)}</td>
        <td>${Format.price(s.end_avg_cost || null)}</td>
        <td>${Format.number(s.end_market_value)}</td>
        <td>${s.sells || s.end_capital_pool ? Format.number(s.end_capital_pool) : '-'}</td>
        <td class="activity-cell">${!s.sells ? '每月買進一次，不賣出'
          : `<span class="buy-count">${s.num_buys}</span> 買 / <span class="sell-count">${s.num_sells}</span> 賣 · ${s.num_completed_rounds} 輪`}</td>
      </tr>`);
    this.html('dca-positions', this.table(['方案', '期末收盤', '期末持股', '成本均價', '持股市值', '資本池', '交易活動'], rows));
  }
}

new DcaPage().start();
