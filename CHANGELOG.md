# Changelog

All notable changes to `fillsheet` are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2026-12-13

### Added
- Zero-dependency Python 3.10+ CLI and library (`fillsheet`).
- Multi-format, auto-encoding CSV ingestion supporting UTF-8, UTF-8-BOM, Big5/CP950, Taiwan ROC calendar dates, generic English/Chinese broker logs, TradingView Strategy Tester exports, Interactive Brokers (IBKR) Activity Statements, and custom JSON column mappings.
- Realistic brokerage fee and transaction tax presets for Taiwan (`tw`: 0.1425% × discount, odd-lot minimum, 0.3% stock / 0.15% day-trade / 0.1% equity ETF / 0% bond ETF tax), US (`us`), IBKR US (`us-ibkr`), and custom rules.
- FIFO and Average-Cost position matching engine supporting long/short positions, partial fills, scaling, reversals, and open position tracking.
- Portfolio performance, drawdown, cost-drag, risk-adjusted ratio (Sharpe, Sortino, Calmar), symbol, monthly, and weekday analytics.
- Single-file, 100% offline interactive HTML tearsheet generator (zero CDN links, dark/light toggle, English and Traditional Chinese UI) plus Terminal, Markdown, and JSON exporters.
