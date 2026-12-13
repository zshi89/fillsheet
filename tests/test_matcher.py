"""Unit tests for FIFO and Average-Cost matching engine."""

from __future__ import annotations

from datetime import datetime

import pytest

from fillsheet.fees import get_fee_model
from fillsheet.matcher import match_fills
from fillsheet.models import Fill


def test_fifo_vs_average_cost_scaling_in() -> None:
    fills = [
        Fill(datetime(2026, 1, 2), "AAPL", "BUY", 10, 100.0, fee=2.0),
        Fill(datetime(2026, 1, 5), "AAPL", "BUY", 10, 120.0, fee=2.0),
        Fill(datetime(2026, 1, 10), "AAPL", "SELL", 10, 130.0, fee=2.0),
    ]
    fee_model = get_fee_model("us")

    # FIFO closes the first lot @ 100 -> gross 300, fees 2 + 2 = 4 -> net 296; open lot @ 120
    fifo_trades, fifo_open, _ = match_fills(fills, fee_model=fee_model, method="fifo")
    assert len(fifo_trades) == 1
    assert fifo_trades[0].entry_price == pytest.approx(100.0)
    assert fifo_trades[0].gross_pnl == pytest.approx(300.0)
    assert fifo_trades[0].net_pnl == pytest.approx(296.0)
    assert len(fifo_open) == 1
    assert fifo_open[0].avg_entry_price == pytest.approx(120.0)

    # Average-cost closes 10 shares at avg entry 110 -> gross 200, entry fee 2, exit fee 2 -> net 196
    avg_trades, avg_open, _ = match_fills(fills, fee_model=fee_model, method="average")
    assert len(avg_trades) == 1
    assert avg_trades[0].entry_price == pytest.approx(110.0)
    assert avg_trades[0].gross_pnl == pytest.approx(200.0)
    assert avg_trades[0].net_pnl == pytest.approx(196.0)
    assert len(avg_open) == 1
    assert avg_open[0].avg_entry_price == pytest.approx(110.0)


def test_taiwan_day_trade_auto_detection_halves_sell_tax() -> None:
    fee_model = get_fee_model("tw", discount=0.6)
    fills = [
        # Same day buy + sell -> 0.15% day-trade tax
        Fill(datetime(2026, 3, 4, 9, 15), "2603", "BUY", 1000, 200.0),
        Fill(datetime(2026, 3, 4, 12, 30), "2603", "SELL", 1000, 210.0),
        # Multi-day buy + sell -> 0.3% regular tax
        Fill(datetime(2026, 3, 5, 9, 15), "2603", "BUY", 1000, 200.0),
        Fill(datetime(2026, 3, 10, 12, 30), "2603", "SELL", 1000, 210.0),
    ]
    trades, open_pos, _ = match_fills(fills, fee_model=fee_model, method="fifo")
    assert len(open_pos) == 0
    assert len(trades) == 2

    dt_trade, swing_trade = trades[0], trades[1]
    assert dt_trade.is_day_trade is True
    assert dt_trade.tax == pytest.approx(315.0)  # floor(210,000 * 0.0015)
    assert swing_trade.is_day_trade is False
    assert swing_trade.tax == pytest.approx(630.0)  # floor(210,000 * 0.003)


def test_short_selling_and_position_reversal() -> None:
    fee_model = get_fee_model("zero")
    fills = [
        Fill(datetime(2026, 2, 1), "TSLA", "BUY", 10, 200.0),
        # Sell 25 reverses from +10 LONG to -15 SHORT
        Fill(datetime(2026, 2, 5), "TSLA", "SELL", 25, 220.0),
        # Cover 15 SHORT at 190 -> profit of (220 - 190) * 15 = 450
        Fill(datetime(2026, 2, 9), "TSLA", "BUY", 15, 190.0),
    ]
    trades, open_pos, warnings = match_fills(fills, fee_model=fee_model, method="fifo")
    assert len(open_pos) == 0
    assert len(trades) == 2
    assert len(warnings) == 1
    assert trades[0].direction == "LONG"
    assert trades[0].net_pnl == pytest.approx(200.0)
    assert trades[1].direction == "SHORT"
    assert trades[1].net_pnl == pytest.approx(450.0)


def test_explicit_fees_preserved_unless_recalculated() -> None:
    fee_model = get_fee_model("tw", discount=0.6)
    fills = [
        Fill(datetime(2026, 1, 2), "2330", "BUY", 1000, 1000.0, fee=123.0, tax=0.0),
        Fill(datetime(2026, 1, 8), "2330", "SELL", 1000, 1050.0, fee=456.0, tax=789.0),
    ]
    kept, _, _ = match_fills(fills, fee_model=fee_model, recalculate_fees=False)
    assert kept[0].entry_fee == 123.0
    assert kept[0].exit_fee == 456.0
    assert kept[0].tax == 789.0

    recalc, _, _ = match_fills(fills, fee_model=fee_model, recalculate_fees=True)
    assert recalc[0].entry_fee == 855.0
    assert recalc[0].tax == 3150.0
