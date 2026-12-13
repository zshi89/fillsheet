"""Unit tests for brokerage fee and transaction tax rules."""

from __future__ import annotations

from datetime import datetime

import pytest

from fillsheet.fees import get_fee_model, infer_tw_asset_type
from fillsheet.models import Fill


def _make_fill(
    symbol: str = "2330",
    side: str = "SELL",
    quantity: float = 1000,
    price: float = 1000.0,
) -> Fill:
    return Fill(
        timestamp=datetime(2026, 3, 10, 10, 0),
        symbol=symbol,
        side=side,  # type: ignore[arg-type]
        quantity=quantity,
        price=price,
    )


def test_infer_tw_asset_type() -> None:
    assert infer_tw_asset_type("2330") == "stock"
    assert infer_tw_asset_type("2330.TW") == "stock"
    assert infer_tw_asset_type("0050") == "etf"
    assert infer_tw_asset_type("006208") == "etf"
    assert infer_tw_asset_type("00631L") == "etf"
    assert infer_tw_asset_type("00679B") == "bond_etf"
    assert infer_tw_asset_type("00937B.TWO") == "bond_etf"


def test_tw_commission_whole_lot_discount_and_floor() -> None:
    model = get_fee_model("tw", discount=0.6)
    # 1,000 shares * 1,000 = 1,000,000 * 0.001425 * 0.6 = 855.0
    assert model.compute_fee(_make_fill("2330", "BUY", 1000, 1000.0)) == 855.0

    # Small whole-lot trade triggers NT$20 minimum
    assert model.compute_fee(_make_fill("2884", "BUY", 1000, 10.0)) == 20.0

    # Odd-lot trade (<1000 shares) triggers NT$1 minimum instead of NT$20
    assert model.compute_fee(_make_fill("2884", "BUY", 10, 10.0)) == 1.0

    # 2.8折 (0.28) floor to integer TWD: 500,000 * 0.001425 * 0.28 = 199.5 -> 199
    model_28 = get_fee_model("tw", discount=0.28)
    assert model_28.compute_fee(_make_fill("2317", "BUY", 2000, 250.0)) == 199.0


def test_tw_sell_tax_stock_daytrade_etf_bond_etf() -> None:
    model = get_fee_model("tw")
    # Buy side pays zero tax
    assert model.compute_tax(_make_fill("2330", "BUY", 1000, 1000.0)) == 0.0
    # Common stock regular sell: 0.3% = 3,000
    assert model.compute_tax(_make_fill("2330", "SELL", 1000, 1000.0), is_day_trade=False) == 3000.0
    # Common stock day-trade sell: 0.15% = 1,500
    assert model.compute_tax(_make_fill("2330", "SELL", 1000, 1000.0), is_day_trade=True) == 1500.0
    # Equity ETF sell (0050): 0.1% = 200
    assert model.compute_tax(_make_fill("0050", "SELL", 1000, 200.0)) == 200.0
    # Bond ETF sell (00679B): 0% tax exempt
    assert model.compute_tax(_make_fill("00679B", "SELL", 1000, 30.0)) == 0.0


def test_us_and_ibkr_presets() -> None:
    us = get_fee_model("us")
    assert us.currency == "USD"
    assert us.compute_fee(_make_fill("AAPL", "BUY", 100, 200.0)) == 0.0
    assert us.compute_tax(_make_fill("AAPL", "SELL", 100, 200.0)) == 0.0

    ibkr = get_fee_model("us-ibkr")
    # 50 shares * $0.005 = $0.25 -> min $1.00
    assert ibkr.compute_fee(_make_fill("AAPL", "BUY", 50, 200.0)) == 1.0
    # 500 shares * $0.005 = $2.50
    assert ibkr.compute_fee(_make_fill("AAPL", "BUY", 500, 200.0)) == 2.5
    # Low-price stock ($200 notional): raw 1000 * $0.005 = $5.00 -> capped at 1% = $2.00
    assert ibkr.compute_fee(_make_fill("PENNY", "BUY", 1000, 0.20)) == 2.0
    # Very low notional ($50): 1% cap = $0.50 -> floored by $1.00 minimum
    assert ibkr.compute_fee(_make_fill("MICRO", "BUY", 1000, 0.05)) == 1.0


def test_unknown_market_raises() -> None:
    with pytest.raises(ValueError, match="Unsupported market preset"):
        get_fee_model("mars")
