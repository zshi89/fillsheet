"""Portfolio and trade-level performance & risk analytics engine."""

from __future__ import annotations

import math
from collections import defaultdict
from datetime import date, timedelta

from .fees import FeeModel, get_fee_model
from .matcher import match_fills
from .models import (
    AnalysisResult,
    ClosedTrade,
    EquityPoint,
    Fill,
    MatchingMethod,
    MonthlyMetrics,
    OpenPosition,
    PortfolioMetrics,
    SymbolMetrics,
    WeekdayMetrics,
)

_WEEKDAY_NAMES = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


def _mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def _sample_std(values: list[float]) -> float:
    n = len(values)
    if n < 2:
        return 0.0
    avg = _mean(values)
    var = sum((x - avg) ** 2 for x in values) / (n - 1)
    return math.sqrt(var)


def _compute_streaks(trades: list[ClosedTrade]) -> tuple[int, int]:
    max_win = 0
    max_loss = 0
    cur_win = 0
    cur_loss = 0
    for t in trades:
        if t.net_pnl > 0:
            cur_win += 1
            cur_loss = 0
            max_win = max(max_win, cur_win)
        elif t.net_pnl < 0:
            cur_loss += 1
            cur_win = 0
            max_loss = max(max_loss, cur_loss)
        else:
            cur_win = 0
            cur_loss = 0
    return max_win, max_loss


def _build_equity_curve(
    trades: list[ClosedTrade],
    initial_capital: float | None,
) -> tuple[list[EquityPoint], float, float | None, float]:
    """Compute trade-by-trade realized equity curve, max drawdown, and max DD duration."""
    if not trades:
        return [], 0.0, (0.0 if initial_capital else None), 0.0

    base = initial_capital if (initial_capital is not None and initial_capital > 0) else 0.0
    cum_gross = 0.0
    cum_net = 0.0
    peak = base
    peak_time = trades[0].entry_time
    max_dd = 0.0
    max_dd_pct: float | None = 0.0 if base > 0 else None
    max_dd_duration_days = 0.0

    curve: list[EquityPoint] = []
    for t in trades:
        cum_gross += t.gross_pnl
        cum_net += t.net_pnl
        equity = base + cum_net

        if equity >= peak:
            peak = equity
            peak_time = t.exit_time
            dd = 0.0
            dd_pct = 0.0
        else:
            dd = equity - peak
            dd_pct = (dd / peak * 100.0) if (base > 0 and peak > 0) else 0.0
            duration = max(0.0, (t.exit_time - peak_time).total_seconds() / 86400.0)
            max_dd_duration_days = max(max_dd_duration_days, duration)

        if dd < max_dd:
            max_dd = dd
        if max_dd_pct is not None and dd_pct < max_dd_pct:
            max_dd_pct = dd_pct

        curve.append(
            EquityPoint(
                timestamp=t.exit_time,
                date_str=t.exit_time.strftime("%Y-%m-%d"),
                trade_id=t.trade_id,
                symbol=t.symbol,
                trade_net_pnl=t.net_pnl,
                cumulative_gross_pnl=cum_gross,
                cumulative_net_pnl=cum_net,
                equity=equity,
                drawdown=dd,
                drawdown_pct=dd_pct,
            )
        )

    return curve, max_dd, max_dd_pct, max_dd_duration_days


def _compute_daily_ratios(
    trades: list[ClosedTrade],
    initial_capital: float | None,
) -> tuple[float | None, float | None]:
    """Compute annualized Sharpe and Sortino ratios from daily realized equity returns."""
    if not trades or initial_capital is None or initial_capital <= 0:
        return None, None

    pnl_by_day: dict[date, float] = defaultdict(float)
    for t in trades:
        pnl_by_day[t.exit_time.date()] += t.net_pnl

    start_d = min(pnl_by_day)
    end_d = max(pnl_by_day)
    if start_d == end_d:
        return None, None

    daily_returns: list[float] = []
    equity = initial_capital
    cur = start_d
    while cur <= end_d:
        # Include weekdays and any weekend days that actually had fills (e.g., crypto)
        if cur.weekday() < 5 or cur in pnl_by_day:
            day_pnl = pnl_by_day.get(cur, 0.0)
            if equity > 0:
                daily_returns.append(day_pnl / equity)
            equity += day_pnl
        cur += timedelta(days=1)

    if len(daily_returns) < 2:
        return None, None

    avg_r = _mean(daily_returns)
    std_r = _sample_std(daily_returns)
    sharpe = (avg_r / std_r) * math.sqrt(252.0) if std_r > 1e-12 else None

    # Downside deviation (MAR = 0) across all trading days
    downside_sq = [min(0.0, r) ** 2 for r in daily_returns]
    downside_dev = math.sqrt(sum(downside_sq) / len(daily_returns))
    sortino = (avg_r / downside_dev) * math.sqrt(252.0) if downside_dev > 1e-12 else None

    return sharpe, sortino


def _compute_symbol_breakdown(trades: list[ClosedTrade]) -> list[SymbolMetrics]:
    grouped: dict[str, list[ClosedTrade]] = defaultdict(list)
    for t in trades:
        grouped[t.symbol].append(t)

    abs_total = sum(abs(sum(t.net_pnl for t in ts)) for ts in grouped.values())

    rows: list[SymbolMetrics] = []
    for sym, ts in grouped.items():
        wins = [t for t in ts if t.net_pnl > 0]
        losses = [t for t in ts if t.net_pnl < 0]
        breakevens = len(ts) - len(wins) - len(losses)
        gross_win = sum(t.net_pnl for t in wins)
        gross_loss = abs(sum(t.net_pnl for t in losses))
        net_pnl = sum(t.net_pnl for t in ts)
        pf = (gross_win / gross_loss) if gross_loss > 0 else None
        share = (net_pnl / abs_total * 100.0) if abs_total > 0 else 0.0

        rows.append(
            SymbolMetrics(
                symbol=sym,
                trade_count=len(ts),
                wins=len(wins),
                losses=len(losses),
                breakevens=breakevens,
                win_rate=(len(wins) / len(ts) * 100.0) if ts else 0.0,
                gross_pnl=sum(t.gross_pnl for t in ts),
                net_pnl=net_pnl,
                total_fees=sum(t.total_fees for t in ts),
                total_tax=sum(t.tax for t in ts),
                avg_return_pct=_mean([t.return_pct for t in ts]),
                avg_holding_days=_mean([t.holding_days for t in ts]),
                profit_factor=pf,
                pnl_share_pct=share,
            )
        )

    rows.sort(key=lambda r: r.net_pnl, reverse=True)
    return rows


def _compute_monthly_breakdown(
    trades: list[ClosedTrade],
    initial_capital: float | None,
) -> list[MonthlyMetrics]:
    grouped: dict[tuple[int, int], list[ClosedTrade]] = defaultdict(list)
    for t in trades:
        grouped[(t.exit_time.year, t.exit_time.month)].append(t)

    rows: list[MonthlyMetrics] = []
    running_equity = initial_capital if (initial_capital is not None and initial_capital > 0) else None

    for ym in sorted(grouped):
        year, month = ym
        ts = grouped[ym]
        gross = sum(t.gross_pnl for t in ts)
        net = sum(t.net_pnl for t in ts)
        wins = sum(1 for t in ts if t.net_pnl > 0)
        ret_pct: float | None = None
        if running_equity is not None and running_equity > 0:
            ret_pct = net / running_equity * 100.0
            running_equity += net

        rows.append(
            MonthlyMetrics(
                year=year,
                month=month,
                label=f"{year:04d}-{month:02d}",
                trade_count=len(ts),
                wins=wins,
                gross_pnl=gross,
                net_pnl=net,
                return_pct=ret_pct,
            )
        )
    return rows


def _compute_weekday_breakdown(trades: list[ClosedTrade]) -> list[WeekdayMetrics]:
    grouped: dict[int, list[ClosedTrade]] = defaultdict(list)
    for t in trades:
        grouped[t.exit_time.weekday()].append(t)

    rows: list[WeekdayMetrics] = []
    for wd in sorted(grouped):
        ts = grouped[wd]
        wins = sum(1 for t in ts if t.net_pnl > 0)
        net = sum(t.net_pnl for t in ts)
        rows.append(
            WeekdayMetrics(
                weekday=wd,
                name=_WEEKDAY_NAMES[wd],
                trade_count=len(ts),
                win_rate=(wins / len(ts) * 100.0) if ts else 0.0,
                net_pnl=net,
                avg_pnl=net / len(ts) if ts else 0.0,
            )
        )
    return rows


def compute_metrics(
    *,
    total_fills: int,
    closed_trades: list[ClosedTrade],
    open_positions: list[OpenPosition],
    initial_capital: float | None,
    currency: str,
) -> tuple[
    PortfolioMetrics,
    list[EquityPoint],
    list[SymbolMetrics],
    list[MonthlyMetrics],
    list[WeekdayMetrics],
]:
    """Compute all portfolio, risk, cost-drag, symbol, monthly, and weekday metrics."""
    curve, max_dd, max_dd_pct, max_dd_dur = _build_equity_curve(closed_trades, initial_capital)
    by_symbol = _compute_symbol_breakdown(closed_trades)
    by_month = _compute_monthly_breakdown(closed_trades, initial_capital)
    by_weekday = _compute_weekday_breakdown(closed_trades)

    wins = [t for t in closed_trades if t.net_pnl > 0]
    losses = [t for t in closed_trades if t.net_pnl < 0]
    breakevens = len(closed_trades) - len(wins) - len(losses)

    gross_pnl = sum(t.gross_pnl for t in closed_trades)
    total_fees = sum(t.total_fees for t in closed_trades)
    total_tax = sum(t.tax for t in closed_trades)
    total_costs = total_fees + total_tax
    net_pnl = sum(t.net_pnl for t in closed_trades)
    cost_drag_pct = (total_costs / gross_pnl * 100.0) if gross_pnl > 0 else None

    gross_win = sum(t.net_pnl for t in wins)
    gross_loss = abs(sum(t.net_pnl for t in losses))
    profit_factor = (gross_win / gross_loss) if gross_loss > 0 else None

    avg_win = _mean([t.net_pnl for t in wins])
    avg_loss = _mean([t.net_pnl for t in losses])
    payoff_ratio = (avg_win / abs(avg_loss)) if (wins and losses and avg_loss != 0) else None

    largest_win = max((t.net_pnl for t in wins), default=0.0)
    largest_loss = min((t.net_pnl for t in losses), default=0.0)
    max_consec_wins, max_consec_losses = _compute_streaks(closed_trades)

    start_dt = min((t.entry_time for t in closed_trades), default=None)
    end_dt = max((t.exit_time for t in closed_trades), default=None)
    span_days = max(0, (end_dt.date() - start_dt.date()).days) if (start_dt and end_dt) else 0

    has_capital = initial_capital is not None and initial_capital > 0
    ending_equity = (initial_capital + net_pnl) if has_capital and initial_capital is not None else None
    total_return_pct = (
        (net_pnl / initial_capital * 100.0) if has_capital and initial_capital is not None else None
    )

    # Only report CAGR when the trading span is at least 30 days to avoid distorted annualization.
    cagr_pct: float | None = None
    if has_capital and initial_capital is not None and ending_equity is not None and ending_equity > 0 and span_days >= 30:
        years = span_days / 365.25
        cagr_pct = ((ending_equity / initial_capital) ** (1.0 / years) - 1.0) * 100.0

    sharpe, sortino = _compute_daily_ratios(closed_trades, initial_capital)
    calmar: float | None = None
    if cagr_pct is not None and max_dd_pct is not None and max_dd_pct < 0:
        calmar = cagr_pct / abs(max_dd_pct)

    top_symbol = by_symbol[0].symbol if by_symbol else None
    top_share = by_symbol[0].pnl_share_pct if by_symbol else None

    metrics = PortfolioMetrics(
        total_fills=total_fills,
        closed_trades=len(closed_trades),
        open_positions_count=len(open_positions),
        winning_trades=len(wins),
        losing_trades=len(losses),
        breakeven_trades=breakevens,
        win_rate=(len(wins) / len(closed_trades) * 100.0) if closed_trades else 0.0,
        gross_pnl=gross_pnl,
        total_fees=total_fees,
        total_tax=total_tax,
        total_costs=total_costs,
        net_pnl=net_pnl,
        cost_drag_pct=cost_drag_pct,
        initial_capital=initial_capital if has_capital else None,
        ending_equity=ending_equity,
        total_return_pct=total_return_pct,
        cagr_pct=cagr_pct,
        max_drawdown=max_dd,
        max_drawdown_pct=max_dd_pct,
        max_drawdown_duration_days=max_dd_dur,
        profit_factor=profit_factor,
        payoff_ratio=payoff_ratio,
        expectancy=_mean([t.net_pnl for t in closed_trades]),
        expectancy_pct=_mean([t.return_pct for t in closed_trades]),
        avg_win=avg_win,
        avg_loss=avg_loss,
        largest_win=largest_win,
        largest_loss=largest_loss,
        max_consecutive_wins=max_consec_wins,
        max_consecutive_losses=max_consec_losses,
        avg_holding_days=_mean([t.holding_days for t in closed_trades]),
        avg_win_holding_days=_mean([t.holding_days for t in wins]),
        avg_loss_holding_days=_mean([t.holding_days for t in losses]),
        sharpe_ratio=sharpe,
        sortino_ratio=sortino,
        calmar_ratio=calmar,
        day_trades_count=sum(1 for t in closed_trades if t.is_day_trade),
        top_symbol=top_symbol,
        top_symbol_pnl_share_pct=top_share,
        start_date=start_dt.strftime("%Y-%m-%d") if start_dt else None,
        end_date=end_dt.strftime("%Y-%m-%d") if end_dt else None,
        span_days=span_days,
        currency=currency,
    )
    return metrics, curve, by_symbol, by_month, by_weekday


def analyze_fills(
    fills: list[Fill],
    *,
    title: str = "Trading Performance Tearsheet",
    market: str = "us",
    fee_model: FeeModel | None = None,
    discount: float | None = None,
    fee_rate: float | None = None,
    flat_fee: float | None = None,
    per_share_fee: float | None = None,
    min_fee: float | None = None,
    sell_tax_rate: float | None = None,
    currency: str | None = None,
    matching_method: MatchingMethod = "fifo",
    initial_capital: float | None = None,
    recalculate_fees: bool = False,
    auto_detect_day_trade: bool = True,
) -> AnalysisResult:
    """Run end-to-end matching and analytics on a list of ``Fill`` objects."""
    resolved_fee_model = fee_model or get_fee_model(
        market,
        discount=discount,
        fee_rate=fee_rate,
        flat_fee=flat_fee,
        per_share_fee=per_share_fee,
        min_fee=min_fee,
        sell_tax_rate=sell_tax_rate,
        currency=currency,
    )

    inferred_ccy = next((f.currency for f in fills if f.currency), "")
    final_currency = (currency or inferred_ccy or resolved_fee_model.currency).upper()

    closed_trades, open_positions, warnings = match_fills(
        fills,
        fee_model=resolved_fee_model,
        method=matching_method,
        recalculate_fees=recalculate_fees,
        auto_detect_day_trade=auto_detect_day_trade,
    )

    metrics, curve, by_symbol, by_month, by_weekday = compute_metrics(
        total_fills=len(fills),
        closed_trades=closed_trades,
        open_positions=open_positions,
        initial_capital=initial_capital,
        currency=final_currency,
    )

    return AnalysisResult(
        title=title,
        market=resolved_fee_model.name,
        matching_method=matching_method,
        currency=final_currency,
        metrics=metrics,
        closed_trades=closed_trades,
        open_positions=open_positions,
        equity_curve=curve,
        by_symbol=by_symbol,
        by_month=by_month,
        by_weekday=by_weekday,
        warnings=warnings,
    )
