# fillsheet

[![CI](https://github.com/zshi89/fillsheet/actions/workflows/ci.yml/badge.svg)](https://github.com/zshi89/fillsheet/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/downloads/)
[![Zero Dependencies](https://img.shields.io/badge/dependencies-0-brightgreen.svg)](#why-fillsheet)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

**Zero-dependency, 100% local trade journal & backtest tearsheet generator.**  
Turn any broker statement or backtest fill CSV into a single, self-contained **offline interactive HTML performance report** — plus Markdown & JSON summaries — without uploading private trading history to the cloud.

[繁體中文說明 (README.zh-TW.md)](README.zh-TW.md)

---

## Why `fillsheet`?

- **Zero third-party dependencies**: Pure Python 3.10+ standard library. Installs in under a second and never breaks on `pandas` / `numpy` / `matplotlib` version conflicts.
- **100% private & offline**: Runs locally, makes zero network calls, and embeds all CSS/SVG/JS directly into a single HTML file (zero CDN links). Your broker statements never leave your machine.
- **Trade-fill native**: Unlike daily-return tearsheet libraries, `fillsheet` matches real buy/sell execution fills (**FIFO** or **Average Cost**), handles partial exits, scaling, short selling, reversals, and tracks open positions.
- **Realistic fee & tax audit (US & Taiwan)**: Automatically exposes **Cost Drag** — how much of your gross profit is eaten by brokerage fees and transaction taxes. Built-in presets for **US** (zero-commission & IBKR) and **Taiwan (TWSE/TPEx)** including broker discounts, odd-lot minimums, 0.3% stock tax, 0.15% same-day day-trade tax, 0.1% equity ETF tax, and 0% bond ETF tax.
- **Messy broker CSV friendly**: Auto-detects UTF-8, UTF-8-BOM, and Taiwan **Big5/CP950** encodings, parses Taiwan **ROC calendar dates** (`115/03/15`), supports **Generic CSV**, **Taiwan Broker CSVs** (including `張數` lot columns), **TradingView Strategy Tester**, **Interactive Brokers (IBKR)** Activity Statements, and custom JSON column maps.

---

## Quick Start

### Install (from GitHub)

```bash
pip install git+https://github.com/zshi89/fillsheet.git
```

Or clone and run locally (zero dependencies needed):

```bash
git clone https://github.com/zshi89/fillsheet.git
cd fillsheet
pip install -e .
```

### Run on Sample Data

**Taiwan equities (0.1425% × 6折 discount, auto day-trade & ETF tax, NT$1,000,000 capital, Traditional Chinese UI):**

```bash
fillsheet examples/tw_trades.csv \
  --market tw \
  --discount 0.6 \
  --capital 1000000 \
  --lang zh \
  -o tw_report.html \
  --markdown tw_summary.md
```

**US equities (zero-commission default, $50,000 capital, English UI):**

```bash
fillsheet examples/us_trades.csv \
  --market us \
  --capital 50000 \
  -o us_report.html
```

**TradingView Strategy Tester CSV:**

```bash
fillsheet examples/tradingview_sample.csv --adapter tradingview --symbol SPY -o tv_report.html
```

---

## What's Inside the HTML Tearsheet?

1. **KPI Hero Cards**: Net P&L, Return % & CAGR, Win Rate & Profit Factor, Max Drawdown ($ / % / Duration), Fee & Tax Cost Drag, Expectancy & Payoff Ratio, Sharpe / Sortino / Calmar.
2. **Equity Curve (Net vs Pre-Cost Gross Overlay)**: Visually shows the gap created by brokerage fees and transaction taxes.
3. **Underwater Drawdown Chart**: Interactive peak-to-trough drawdown timeline.
4. **Cost Audit & Holding Behavior**: Net vs Fees vs Tax bar, Win vs Loss average holding days, streaks, and top-symbol concentration risk.
5. **Monthly Performance Heatmap**: Year × Month calendar grid with YTD totals.
6. **Symbol Attribution**: Horizontal P&L contribution chart + full per-symbol table.
7. **Holding Days vs Return % Scatter Plot**: Immediately spot whether you cut winners early and hold losers too long.
8. **Exit Weekday Breakdown**: P&L and win rate from Monday through Friday.
9. **Interactive Closed Trades Ledger**: Live search, filter pills (Winners / Losers / Long / Short / Day Trades), and sortable columns.
10. **Open Positions Table**: Clean summary of remaining unmatched inventory.
11. **Dark / Light Mode & Print/PDF Support**.

---

## Market Fee & Tax Presets

| Preset (`--market`) | Currency | Brokerage Fee | Sell Transaction Tax |
| --- | --- | --- | --- |
| `us` (default) | `USD` | `$0` (override with `--fee-rate` / `--flat-fee` / `--per-share-fee`) | `0%` |
| `us-ibkr` | `USD` | `$0.005/share`, min `$1.00`, capped at `1%` | `0%` |
| `tw` | `TWD` | `0.1425% × discount` (default `0.6`), floor to integer TWD, min `NT$20` (odd-lot `<1000` shares: min `NT$1`) | Stock `0.3%` · Day-trade `0.15%` (auto-detected) · Equity ETF `0.1%` · Bond ETF (`00xxxB`) `0%` |
| `zero` / `custom` | `USD` | Fully customizable via CLI flags | Fully customizable via `--sell-tax-rate` |

> **Note**: If your CSV already contains explicit `fee` or `tax` values, `fillsheet` preserves your broker's exact numbers unless you pass `--recalculate-fees`.

---

## CSV Format & Adapters

### Minimal Standard CSV

```csv
date,symbol,side,quantity,price,fee,tax,note
2026-01-06 09:15:00,2330,BUY,1000,1040,,,Breakout entry
2026-01-14 13:10:00,2330,SELL,1000,1115,,,Take profit
```

- `fee`, `tax`, `currency`, `asset_type`, `day_trade`, and `note` are all optional.
- Traditional Chinese broker headers (`成交日期`, `股票代號`, `買賣別`, `成交股數` / `張數`, `成交單價`, `手續費`, `交易稅`) and Taiwan ROC dates (`115/01/06`) are recognized automatically.
- Have a custom broker CSV layout? Pass `--column-map map.json`:

```json
{
  "date": "ExecDate",
  "symbol": "Code",
  "side": "Action",
  "quantity": "Shares",
  "price": "FillPrice",
  "fee": "Commission"
}
```

---

## Python Library API

```python
from pathlib import Path
from fillsheet import analyze_csv, render_html, render_markdown

result = analyze_csv(
    "examples/tw_trades.csv",
    market="tw",
    discount=0.28,          # e.g. 2.8折
    initial_capital=1_000_000,
    matching_method="fifo", # or "average"
)

print(result.metrics.net_pnl, result.metrics.win_rate, result.metrics.max_drawdown_pct)

Path("report.html").write_text(render_html(result, lang="en"), encoding="utf-8")
Path("summary.md").write_text(render_markdown(result), encoding="utf-8")
```

---

## Development & Testing

```bash
pip install -e ".[dev]"
pytest -v
ruff check src tests
```

## Contributing

Contributions are welcome! Especially new broker CSV adapters, edge-case tests, and localization improvements. See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE)
