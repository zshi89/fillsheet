"""fillsheet: Zero-dependency, 100% local trade journal & backtest tearsheet generator."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from .analytics import analyze_fills
from .fees import FeeModel, get_fee_model, infer_tw_asset_type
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
from .parsers import load_fills_csv, parse_csv_text
from .report_html import render_html
from .report_text import render_json, render_markdown, render_terminal

__version__ = "0.1.0"


def analyze_csv(
    path: str | Path,
    *,
    title: str = "Trading Performance Tearsheet",
    adapter: str = "auto",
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
    column_map: Mapping[str, str] | None = None,
    default_symbol: str = "STRATEGY",
) -> AnalysisResult:
    """Load a trade CSV file and compute a full performance & cost-drag analysis."""
    fills = load_fills_csv(
        path,
        adapter=adapter,
        market=market,
        column_map=column_map,
        default_symbol=default_symbol,
    )
    return analyze_fills(
        fills,
        title=title,
        market=market,
        fee_model=fee_model,
        discount=discount,
        fee_rate=fee_rate,
        flat_fee=flat_fee,
        per_share_fee=per_share_fee,
        min_fee=min_fee,
        sell_tax_rate=sell_tax_rate,
        currency=currency,
        matching_method=matching_method,
        initial_capital=initial_capital,
        recalculate_fees=recalculate_fees,
        auto_detect_day_trade=auto_detect_day_trade,
    )


__all__ = [
    "__version__",
    "AnalysisResult",
    "ClosedTrade",
    "EquityPoint",
    "FeeModel",
    "Fill",
    "MatchingMethod",
    "MonthlyMetrics",
    "OpenPosition",
    "PortfolioMetrics",
    "SymbolMetrics",
    "WeekdayMetrics",
    "analyze_csv",
    "analyze_fills",
    "get_fee_model",
    "infer_tw_asset_type",
    "load_fills_csv",
    "match_fills",
    "parse_csv_text",
    "render_html",
    "render_json",
    "render_markdown",
    "render_terminal",
]
