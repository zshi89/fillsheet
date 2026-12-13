"""Unit tests for portfolio metrics, drawdowns, ratios, and breakdowns."""

from __future__ import annotations

from datetime import datetime

import pytest

from fillsheet.analytics import analyze_fills
from fillsheet.models import Fill


def test_metrics_drawdown_cost_drag_and_breakdowns() -> None:
    fills = [
        # Trade 1: Win +10,000 gross
        Fill(datetime(2026, 1, 2), "AAA", "BUY", 100, 100.0, fee=10.0, tax=0.0),
        Fill(datetime(2026, 1, 10), "AAA", "SELL", 100, 200.0, fee=20.0, tax=60.0),
        # Trade 2: Loss -4,000 gross
        Fill(datetime(2026, 1, 15), "BBB", "BUY", 100, 100.0, fee=10.0, tax=0.0),
        Fill(datetime(2026, 2, 1), "BBB", "SELL", 100, 60.0, fee=10.0, tax=20.0),
        # Trade 3: Win +6,000 gross (recovers drawdown)
        Fill(datetime(2026, 2, 10), "AAA", "BUY", 100, 100.0, fee=10.0, tax=0.0),
        Fill(datetime(2026, 3, 5), "AAA", "SELL", 100, 160.0, fee=15.0, tax=45.0),
    ]
    res = analyze_fills(fills, market="us", initial_capital=100_000.0)
    m = res.metrics

    assert m.closed_trades == 3
    assert m.winning_trades == 2
    assert m.losing_trades == 1
    assert m.win_rate == pytest.approx(66.6667, rel=1e-3)
    assert m.gross_pnl == pytest.approx(12_000.0)
    assert m.total_fees == pytest.approx(75.0)
    assert m.total_tax == pytest.approx(125.0)
    assert m.total_costs == pytest.approx(200.0)
    assert m.net_pnl == pytest.approx(11_800.0)
    assert m.cost_drag_pct == pytest.approx(200.0 / 12_000.0 * 100.0)

    # Peak after Trade 1 = 109,910; after Trade 2 = 105,870 -> DD = -4,040
    assert m.max_drawdown == pytest.approx(-4040.0)
    assert m.max_drawdown_pct == pytest.approx(-4040.0 / 109_910.0 * 100.0, rel=1e-4)
    assert m.total_return_pct == pytest.approx(11.8)
    assert m.cagr_pct is not None and m.cagr_pct > 0
    assert m.sharpe_ratio is not None
    assert m.sortino_ratio is not None
    assert m.calmar_ratio is not None
    assert m.profit_factor == pytest.approx((9910.0 + 5930.0) / 4040.0, rel=1e-4)

    assert len(res.by_symbol) == 2
    assert res.by_symbol[0].symbol == "AAA"
    assert len(res.by_month) == 3


def test_open_positions_only_dataset() -> None:
    fills = [Fill(datetime(2026, 5, 1), "2330", "BUY", 1000, 1000.0)]
    res = analyze_fills(fills, market="tw", initial_capital=1_000_000.0)
    assert res.metrics.closed_trades == 0
    assert res.metrics.open_positions_count == 1
    assert res.metrics.net_pnl == 0.0
    assert res.metrics.cagr_pct is None
    assert res.metrics.sharpe_ratio is None


def test_short_span_suppresses_misleading_cagr() -> None:
    fills = [
        Fill(datetime(2026, 6, 1), "NVDA", "BUY", 10, 100.0),
        Fill(datetime(2026, 6, 4), "NVDA", "SELL", 10, 110.0),
    ]
    res = analyze_fills(fills, market="us", initial_capital=10_000.0)
    # 3-day span should not produce distorted annualized CAGR
    assert res.metrics.total_return_pct == pytest.approx(1.0)
    assert res.metrics.cagr_pct is None
