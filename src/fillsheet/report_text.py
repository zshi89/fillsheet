"""Terminal, Markdown, and JSON report renderers for fillsheet."""

from __future__ import annotations

import json

from .models import AnalysisResult


def format_currency(amount: float, currency: str, *, signed: bool = False) -> str:
    """Format a monetary amount with standard currency prefix."""
    prefixes = {
        "TWD": "NT$",
        "USD": "$",
        "EUR": "€",
        "GBP": "£",
        "JPY": "¥",
        "HKD": "HK$",
    }
    prefix = prefixes.get(currency.upper(), f"{currency.upper()} " if currency else "")
    decimals = 0 if currency.upper() in ("TWD", "JPY") else 2
    sign = ""
    if amount < 0:
        sign = "-"
    elif signed and amount > 0:
        sign = "+"
    return f"{sign}{prefix}{abs(amount):,.{decimals}f}"


def format_pct(value: float | None, *, signed: bool = False) -> str:
    if value is None:
        return "N/A"
    sign = "+" if (signed and value > 0) else ""
    return f"{sign}{value:.2f}%"


def format_ratio(value: float | None) -> str:
    if value is None:
        return "N/A"
    return f"{value:.2f}"


def render_json(result: AnalysisResult, *, indent: int = 2) -> str:
    """Serialize analysis result as formatted JSON."""
    return json.dumps(result.to_dict(), indent=indent, ensure_ascii=False)


def render_terminal(result: AnalysisResult) -> str:
    """Render a compact, readable summary table for CLI terminal output."""
    m = result.metrics
    ccy = result.currency
    period = f"{m.start_date} -> {m.end_date} ({m.span_days}d)" if m.start_date and m.end_date else "No closed trades"

    lines = [
        "=" * 72,
        f"  {result.title}",
        f"  Market: {result.market.upper()} | Method: {result.matching_method.upper()} | Period: {period}",
        "=" * 72,
        f"  Net P&L           : {format_currency(m.net_pnl, ccy, signed=True):>18}   "
        f"Gross P&L     : {format_currency(m.gross_pnl, ccy, signed=True):>16}",
        f"  Total Fees        : {format_currency(m.total_fees, ccy):>18}   "
        f"Total Tax     : {format_currency(m.total_tax, ccy):>16}",
        f"  Cost Drag         : {format_pct(m.cost_drag_pct):>18}   "
        f"Total Return  : {format_pct(m.total_return_pct, signed=True):>16}",
        f"  Closed Trades     : {m.closed_trades:>18}   "
        f"Win Rate      : {format_pct(m.win_rate):>16}",
        f"  Profit Factor     : {format_ratio(m.profit_factor):>18}   "
        f"Payoff Ratio  : {format_ratio(m.payoff_ratio):>16}",
        f"  Expectancy        : {format_currency(m.expectancy, ccy, signed=True):>18}   "
        f"Avg Hold Days : {m.avg_holding_days:>15.1f}d",
        f"  Max Drawdown      : {format_currency(m.max_drawdown, ccy):>18}   "
        f"Max DD %      : {format_pct(m.max_drawdown_pct):>16}",
        f"  Sharpe / Sortino  : {(format_ratio(m.sharpe_ratio) + ' / ' + format_ratio(m.sortino_ratio)):>18}   "
        f"CAGR          : {format_pct(m.cagr_pct, signed=True):>16}",
        f"  Win / Loss Streak : {(str(m.max_consecutive_wins) + 'W / ' + str(m.max_consecutive_losses) + 'L'):>18}   "
        f"Open Pos.     : {m.open_positions_count:>16}",
        "-" * 72,
    ]

    if result.by_symbol:
        lines.append("  Top Symbols by Net P&L:")
        lines.append(f"  {'Symbol':<10} {'Trades':>6} {'Win%':>7} {'Net P&L':>16} {'Costs':>12} {'Avg Hold':>9}")
        for sym in result.by_symbol[:8]:
            lines.append(
                f"  {sym.symbol:<10} {sym.trade_count:>6} {sym.win_rate:>6.1f}% "
                f"{format_currency(sym.net_pnl, ccy, signed=True):>16} "
                f"{format_currency(sym.total_fees + sym.total_tax, ccy):>12} "
                f"{sym.avg_holding_days:>8.1f}d"
            )
        lines.append("-" * 72)

    if m.initial_capital is None and m.closed_trades > 0:
        lines.append("  Tip: pass --capital <amount> to unlock Return %, CAGR, Max DD %, Sharpe, and Sortino.")
    if result.warnings:
        lines.append("  Warnings:")
        for w in result.warnings:
            lines.append(f"    - {w}")

    return "\n".join(lines)


def render_markdown(result: AnalysisResult) -> str:
    """Render a clean Markdown report suitable for Notion, Obsidian, or GitHub."""
    m = result.metrics
    ccy = result.currency
    period = f"{m.start_date} to {m.end_date} ({m.span_days} days)" if m.start_date and m.end_date else "N/A"

    parts = [
        f"# {result.title}",
        "",
        f"- **Market Preset**: `{result.market}` | **Matching**: `{result.matching_method}` | **Currency**: `{ccy}`",
        f"- **Period**: {period} | **Total Fills**: {m.total_fills} | **Closed Trades**: {m.closed_trades} | **Open Positions**: {m.open_positions_count}",
        "",
        "## Performance Summary",
        "",
        "| Metric | Value | Metric | Value |",
        "| --- | ---: | --- | ---: |",
        f"| **Net P&L** | **{format_currency(m.net_pnl, ccy, signed=True)}** | **Gross P&L** | {format_currency(m.gross_pnl, ccy, signed=True)} |",
        f"| **Total Return** | {format_pct(m.total_return_pct, signed=True)} | **CAGR** | {format_pct(m.cagr_pct, signed=True)} |",
        f"| **Total Fees** | {format_currency(m.total_fees, ccy)} | **Total Tax** | {format_currency(m.total_tax, ccy)} |",
        f"| **Cost Drag (% of Gross)** | {format_pct(m.cost_drag_pct)} | **Day Trades** | {m.day_trades_count} |",
        f"| **Win Rate** | {format_pct(m.win_rate)} ({m.winning_trades}W / {m.losing_trades}L / {m.breakeven_trades}BE) | **Profit Factor** | {format_ratio(m.profit_factor)} |",
        f"| **Payoff Ratio** | {format_ratio(m.payoff_ratio)} | **Expectancy / Trade** | {format_currency(m.expectancy, ccy, signed=True)} ({format_pct(m.expectancy_pct, signed=True)}) |",
        f"| **Avg Win / Avg Loss** | {format_currency(m.avg_win, ccy, signed=True)} / {format_currency(m.avg_loss, ccy, signed=True)} | **Best / Worst Trade** | {format_currency(m.largest_win, ccy, signed=True)} / {format_currency(m.largest_loss, ccy, signed=True)} |",
        f"| **Max Drawdown** | {format_currency(m.max_drawdown, ccy)} ({format_pct(m.max_drawdown_pct)}) | **Max DD Duration** | {m.max_drawdown_duration_days:.1f} days |",
        f"| **Sharpe Ratio** | {format_ratio(m.sharpe_ratio)} | **Sortino / Calmar** | {format_ratio(m.sortino_ratio)} / {format_ratio(m.calmar_ratio)} |",
        f"| **Avg Hold (Win / Loss)** | {m.avg_holding_days:.1f}d ({m.avg_win_holding_days:.1f}d / {m.avg_loss_holding_days:.1f}d) | **Max Streaks** | {m.max_consecutive_wins}W / {m.max_consecutive_losses}L |",
        "",
    ]

    if result.by_symbol:
        parts.extend(
            [
                "## Performance by Symbol",
                "",
                "| Symbol | Trades | Win Rate | Gross P&L | Fees & Tax | Net P&L | Avg Return | Avg Hold |",
                "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
            ]
        )
        for s in result.by_symbol:
            parts.append(
                f"| `{s.symbol}` | {s.trade_count} | {s.win_rate:.1f}% | "
                f"{format_currency(s.gross_pnl, ccy, signed=True)} | "
                f"{format_currency(s.total_fees + s.total_tax, ccy)} | "
                f"**{format_currency(s.net_pnl, ccy, signed=True)}** | "
                f"{format_pct(s.avg_return_pct, signed=True)} | {s.avg_holding_days:.1f}d |"
            )
        parts.append("")

    if result.by_month:
        parts.extend(
            [
                "## Monthly Breakdown",
                "",
                "| Month | Trades | Wins | Gross P&L | Net P&L | Return % |",
                "| --- | ---: | ---: | ---: | ---: | ---: |",
            ]
        )
        for mo in result.by_month:
            parts.append(
                f"| {mo.label} | {mo.trade_count} | {mo.wins} | "
                f"{format_currency(mo.gross_pnl, ccy, signed=True)} | "
                f"{format_currency(mo.net_pnl, ccy, signed=True)} | "
                f"{format_pct(mo.return_pct, signed=True)} |"
            )
        parts.append("")

    if result.open_positions:
        parts.extend(
            [
                "## Open Positions (Unmatched)",
                "",
                "| Symbol | Direction | Quantity | Avg Entry Price | Cost Basis | First Entry |",
                "| --- | --- | ---: | ---: | ---: | --- |",
            ]
        )
        for p in result.open_positions:
            parts.append(
                f"| `{p.symbol}` | {p.direction} | {p.quantity:g} | "
                f"{p.avg_entry_price:,.4g} | {format_currency(p.cost_basis, ccy)} | "
                f"{p.first_entry_time.strftime('%Y-%m-%d')} |"
            )
        parts.append("")

    parts.append("---")
    parts.append("*Generated offline by [fillsheet](https://github.com/zshi89/fillsheet) — 100% local, zero cloud upload.*")
    return "\n".join(parts)
