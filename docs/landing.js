/* Landing page: target picker and the live results of strategy Main vs monthly DCA. */
class LandingPage extends Page {
  static STRATEGIES = [
    { label: '策略 Main', file: 'live_trades_main.json' },
    { label: '定期定額', file: 'live_trades_dca.json' },
  ];

  static POSITIONS = { CASH: '空手', HALF: '半倉', FULL: '滿倉' };

  async load() {
    const { targets = [] } = await this.fetchJSON('./targets.json');
    this.renderTargets(targets);
    const rows = await Promise.all(targets.flatMap((target) => LandingPage.STRATEGIES.map(async (s) => ({
      target, label: s.label, data: await this.fetchJSON(`./${target.id}/${s.file}`),
    }))));
    this.renderSummary(rows);
  }

  renderTargets(targets) {
    this.html('target-cards', targets.map((t) => `
      <a class="strategy-card target-card" href="./${t.id}/index.html">
        <div class="strategy-head"><span class="strategy-key">${t.id}</span></div>
        <div class="strategy-subtitle">${t.name}</div>
        <ul class="strategy-desc">
          <li>掛牌日：${t.listing_date}</li>
          <li>${t.split_date ? `分割：${t.split_date}（1:${t.split_ratio}）` : '無股票分割紀錄'}</li>
        </ul>
      </a>`).join(''));
  }

  renderSummary(rows) {
    if (!rows.length) return;
    const asOf = rows.map((r) => r.data.as_of_date).sort().pop();
    this.text('live-summary-subtitle', `自 ${rows[0].data.live_start_date} 起，策略 Main 與定期定額的累積成效｜資料截至 ${asOf}`);
    const sorted = [...rows].sort((a, b) => a.target.id.localeCompare(b.target.id));
    const body = sorted.map(({ target, label, data }, i) => {
      const startsGroup = i > 0 && sorted[i - 1].target.id !== target.id;
      const { total_deposits: deposits = 0, market_value: value = 0, total_assets: assets = 0 } = data.summary;
      const pnl = assets - deposits;
      const position = data.current_round ? data.current_round.position_taken : 'CASH';
      return `<tr class="${startsGroup ? 'target-start' : ''}">
        <td class="target-cell" data-label="標的物">${target.id}</td>
        <td data-label="策略">${label}</td>
        <td data-label="目前部位"><span class="pos-badge ${position.toLowerCase()}">${LandingPage.POSITIONS[position]}</span></td>
        <td data-label="投入本金">${Format.number(deposits)}</td>
        <td data-label="倉位市值">${Format.number(value)}</td>
        <td data-label="目前總資產">${Format.number(assets)}</td>
        <td data-label="目前總損益" class="${Format.tone(pnl)}"><span><strong>${Format.currency(pnl)}</strong> (${Format.pct(deposits ? (pnl / deposits) * 100 : 0)})</span></td>
      </tr>`;
    });
    this.html('live-summary-wrapper', this.table(
      ['標的物', '策略', '目前部位', '投入本金', '倉位市值', '目前總資產', '目前總損益'], body, { cls: 'live-summary-table' }));
  }
}

new LandingPage().start();
