"""Realistic brokerage fee and transaction tax models (Taiwan, US, IBKR, Custom)."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass

from .models import AssetType, Fill

# Taiwan ETFs/ETNs typically start with "00" (e.g., 0050, 0056, 00878, 006208, 00631L).
# Taiwan bond ETFs end with "B" (e.g., 00679B, 00937B) and are exempt from sell tax.
_TW_ETF_RE = re.compile(r"^00\d{2,4}[A-Z]?$")
_TW_BOND_ETF_RE = re.compile(r"^00\d{2,4}B$")


def infer_tw_asset_type(symbol: str) -> AssetType:
    """Infer Taiwan stock asset type from ticker code for accurate tax rates."""
    clean = symbol.strip().upper().removesuffix(".TW").removesuffix(".TWO")
    if _TW_BOND_ETF_RE.match(clean):
        return "bond_etf"
    if _TW_ETF_RE.match(clean):
        return "etf"
    return "stock"


@dataclass(slots=True)
class FeeModel:
    """Configurable brokerage commission and transaction tax calculator."""

    name: str = "us"
    currency: str = "USD"
    # Commission settings
    fee_rate: float = 0.0
    discount: float = 1.0
    flat_fee: float = 0.0
    per_share_fee: float = 0.0
    min_fee: float = 0.0
    odd_lot_min_fee: float | None = None
    odd_lot_threshold: float = 1000.0
    max_fee_rate: float | None = None
    floor_to_int: bool = False
    # Sell transaction tax settings
    sell_tax_rate: float = 0.0
    day_trade_sell_tax_rate: float | None = None
    etf_sell_tax_rate: float | None = None
    bond_etf_sell_tax_rate: float = 0.0

    def compute_fee(self, fill: Fill) -> float:
        """Calculate brokerage commission for a single fill."""
        notional = fill.notional
        if self.per_share_fee > 0:
            raw = self.flat_fee + fill.quantity * self.per_share_fee
        else:
            raw = self.flat_fee + notional * self.fee_rate * self.discount

        if self.max_fee_rate is not None:
            raw = min(raw, notional * self.max_fee_rate)

        if self.floor_to_int:
            raw = float(math.floor(raw))

        min_required = self.min_fee
        if self.odd_lot_min_fee is not None and fill.quantity < self.odd_lot_threshold:
            min_required = self.odd_lot_min_fee

        if raw > 0 or min_required > 0:
            raw = max(raw, min_required)

        return round(raw, 4)

    def compute_tax(
        self,
        fill: Fill,
        *,
        is_day_trade: bool = False,
        quantity_override: float | None = None,
    ) -> float:
        """Calculate transaction tax (applied on SELL side by default)."""
        if fill.side != "SELL":
            return 0.0

        qty = fill.quantity if quantity_override is None else quantity_override
        if qty <= 0:
            return 0.0

        asset_type = fill.asset_type
        if self.name == "tw" and asset_type == "stock":
            asset_type = infer_tw_asset_type(fill.symbol)

        if asset_type == "bond_etf":
            rate = self.bond_etf_sell_tax_rate
        elif asset_type == "etf" and self.etf_sell_tax_rate is not None:
            rate = self.etf_sell_tax_rate
        elif is_day_trade and self.day_trade_sell_tax_rate is not None:
            rate = self.day_trade_sell_tax_rate
        else:
            rate = self.sell_tax_rate

        notional = qty * fill.price
        raw = notional * rate
        if self.floor_to_int:
            return float(math.floor(raw))
        return round(raw, 4)


def get_fee_model(
    market: str = "us",
    *,
    discount: float | None = None,
    fee_rate: float | None = None,
    flat_fee: float | None = None,
    per_share_fee: float | None = None,
    min_fee: float | None = None,
    sell_tax_rate: float | None = None,
    currency: str | None = None,
) -> FeeModel:
    """Build a preset or customized FeeModel.

    Supported market presets:
    - ``tw``: Taiwan equities (TWSE/TPEx): 0.1425% * discount (default 0.6),
      min NT$20 whole lot / NT$1 odd lot (<1000 shares), floor to integer TWD,
      0.3% stock sell tax / 0.15% day-trade tax / 0.1% stock ETF / 0% bond ETF.
    - ``us``: Modern zero-commission US equity brokers (USD).
    - ``us-ibkr``: Interactive Brokers US Fixed ($0.005/share, min $1.00, max 1%).
    - ``zero``: Zero fees and zero taxes (for raw strategy signal inspection).
    """
    key = market.strip().lower()
    if key == "tw":
        model = FeeModel(
            name="tw",
            currency="TWD",
            fee_rate=0.001425,
            discount=0.6 if discount is None else discount,
            min_fee=20.0,
            odd_lot_min_fee=1.0,
            odd_lot_threshold=1000.0,
            floor_to_int=True,
            sell_tax_rate=0.003,
            day_trade_sell_tax_rate=0.0015,
            etf_sell_tax_rate=0.001,
            bond_etf_sell_tax_rate=0.0,
        )
    elif key == "us":
        model = FeeModel(
            name="us",
            currency="USD",
            fee_rate=0.0,
            discount=1.0 if discount is None else discount,
            min_fee=0.0,
            sell_tax_rate=0.0,
        )
    elif key == "us-ibkr":
        model = FeeModel(
            name="us-ibkr",
            currency="USD",
            per_share_fee=0.005,
            min_fee=1.0,
            max_fee_rate=0.01,
            sell_tax_rate=0.0,
        )
    elif key in ("zero", "custom"):
        model = FeeModel(
            name=key,
            currency="USD",
            fee_rate=0.0,
            discount=1.0 if discount is None else discount,
            min_fee=0.0,
            sell_tax_rate=0.0,
        )
    else:
        raise ValueError(
            f"Unsupported market preset: {market!r}. Choose from 'tw', 'us', 'us-ibkr', 'zero', 'custom'."
        )

    if discount is not None:
        model.discount = discount
    if fee_rate is not None:
        model.fee_rate = fee_rate
    if flat_fee is not None:
        model.flat_fee = flat_fee
    if per_share_fee is not None:
        model.per_share_fee = per_share_fee
    if min_fee is not None:
        model.min_fee = min_fee
    if sell_tax_rate is not None:
        model.sell_tax_rate = sell_tax_rate
    if currency is not None:
        model.currency = currency.strip().upper()

    return model
