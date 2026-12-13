"""Core data models for fillsheet."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Any, Literal

Side = Literal["BUY", "SELL"]
Direction = Literal["LONG", "SHORT"]
MatchingMethod = Literal["fifo", "average"]
AssetType = Literal["stock", "etf", "bond_etf", "other"]


def _iso(dt: datetime | None) -> str | None:
    return dt.isoformat(sep=" ", timespec="seconds") if dt is not None else None


@dataclass(slots=True)
class Fill:
    """A single executed order fill (buy or sell)."""

    timestamp: datetime
    symbol: str
    side: Side
    quantity: float
    price: float
    fee: float | None = None
    tax: float | None = None
    currency: str = ""
    asset_type: AssetType = "stock"
    day_trade: bool | None = None
    note: str = ""
    source_row: int = 0

    def __post_init__(self) -> None:
        self.symbol = self.symbol.strip().upper()
        if self.side not in ("BUY", "SELL"):
            raise ValueError(f"Invalid side: {self.side!r}. Expected 'BUY' or 'SELL'.")
        if self.quantity <= 0:
            raise ValueError(f"Quantity must be positive, got {self.quantity}")
        if self.price <= 0:
            raise ValueError(f"Price must be positive, got {self.price}")
        if self.fee is not None and self.fee < 0:
            raise ValueError(f"Fee cannot be negative, got {self.fee}")
        if self.tax is not None and self.tax < 0:
            raise ValueError(f"Tax cannot be negative, got {self.tax}")

    @property
    def notional(self) -> float:
        return self.quantity * self.price


@dataclass(slots=True)
class ClosedTrade:
    """A matched round-trip trade (entry + exit)."""

    trade_id: int
    symbol: str
    direction: Direction
    entry_time: datetime
    exit_time: datetime
    quantity: float
    entry_price: float
    exit_price: float
    entry_fee: float
    exit_fee: float
    tax: float
    gross_pnl: float
    net_pnl: float
    return_pct: float
    holding_days: float
    is_day_trade: bool = False
    note: str = ""

    @property
    def total_fees(self) -> float:
        return self.entry_fee + self.exit_fee

    @property
    def total_cost(self) -> float:
        return self.entry_fee + self.exit_fee + self.tax

    @property
    def cost_basis(self) -> float:
        return self.quantity * self.entry_price

    def to_dict(self) -> dict[str, Any]:
        return {
            "trade_id": self.trade_id,
            "symbol": self.symbol,
            "direction": self.direction,
            "entry_time": _iso(self.entry_time),
            "exit_time": _iso(self.exit_time),
            "quantity": round(self.quantity, 6),
            "entry_price": round(self.entry_price, 6),
            "exit_price": round(self.exit_price, 6),
            "entry_fee": round(self.entry_fee, 4),
            "exit_fee": round(self.exit_fee, 4),
            "tax": round(self.tax, 4),
            "gross_pnl": round(self.gross_pnl, 4),
            "net_pnl": round(self.net_pnl, 4),
            "return_pct": round(self.return_pct, 4),
            "holding_days": round(self.holding_days, 4),
            "is_day_trade": self.is_day_trade,
            "note": self.note,
        }


@dataclass(slots=True)
class OpenPosition:
    """An unmatched position still open at the end of the fill log."""

    symbol: str
    direction: Direction
    quantity: float
    avg_entry_price: float
    cost_basis: float
    accumulated_fees: float
    first_entry_time: datetime
    last_entry_time: datetime

    def to_dict(self) -> dict[str, Any]:
        return {
            "symbol": self.symbol,
            "direction": self.direction,
            "quantity": round(self.quantity, 6),
            "avg_entry_price": round(self.avg_entry_price, 6),
            "cost_basis": round(self.cost_basis, 4),
            "accumulated_fees": round(self.accumulated_fees, 4),
            "first_entry_time": _iso(self.first_entry_time),
            "last_entry_time": _iso(self.last_entry_time),
        }


@dataclass(slots=True)
class EquityPoint:
    """Point on the realized equity & drawdown curve after each closed trade."""

    timestamp: datetime
    date_str: str
    trade_id: int
    symbol: str
    trade_net_pnl: float
    cumulative_gross_pnl: float
    cumulative_net_pnl: float
    equity: float
    drawdown: float
    drawdown_pct: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "timestamp": _iso(self.timestamp),
            "date_str": self.date_str,
            "trade_id": self.trade_id,
            "symbol": self.symbol,
            "trade_net_pnl": round(self.trade_net_pnl, 4),
            "cumulative_gross_pnl": round(self.cumulative_gross_pnl, 4),
            "cumulative_net_pnl": round(self.cumulative_net_pnl, 4),
            "equity": round(self.equity, 4),
            "drawdown": round(self.drawdown, 4),
            "drawdown_pct": round(self.drawdown_pct, 4),
        }


@dataclass(slots=True)
class SymbolMetrics:
    """Aggregated performance stats for a single ticker symbol."""

    symbol: str
    trade_count: int
    wins: int
    losses: int
    breakevens: int
    win_rate: float
    gross_pnl: float
    net_pnl: float
    total_fees: float
    total_tax: float
    avg_return_pct: float
    avg_holding_days: float
    profit_factor: float | None
    pnl_share_pct: float

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        for key, value in data.items():
            if isinstance(value, float):
                data[key] = round(value, 4)
        return data


@dataclass(slots=True)
class MonthlyMetrics:
    """Aggregated realized performance for one calendar month."""

    year: int
    month: int
    label: str
    trade_count: int
    wins: int
    gross_pnl: float
    net_pnl: float
    return_pct: float | None

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        for key, value in data.items():
            if isinstance(value, float):
                data[key] = round(value, 4)
        return data


@dataclass(slots=True)
class WeekdayMetrics:
    """Aggregated performance by exit day-of-week (0=Mon .. 6=Sun)."""

    weekday: int
    name: str
    trade_count: int
    win_rate: float
    net_pnl: float
    avg_pnl: float

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        for key, value in data.items():
            if isinstance(value, float):
                data[key] = round(value, 4)
        return data


@dataclass(slots=True)
class PortfolioMetrics:
    """Headline performance & risk-adjusted audit metrics."""

    total_fills: int
    closed_trades: int
    open_positions_count: int
    winning_trades: int
    losing_trades: int
    breakeven_trades: int
    win_rate: float
    gross_pnl: float
    total_fees: float
    total_tax: float
    total_costs: float
    net_pnl: float
    cost_drag_pct: float | None
    initial_capital: float | None
    ending_equity: float | None
    total_return_pct: float | None
    cagr_pct: float | None
    max_drawdown: float
    max_drawdown_pct: float | None
    max_drawdown_duration_days: float
    profit_factor: float | None
    payoff_ratio: float | None
    expectancy: float
    expectancy_pct: float
    avg_win: float
    avg_loss: float
    largest_win: float
    largest_loss: float
    max_consecutive_wins: int
    max_consecutive_losses: int
    avg_holding_days: float
    avg_win_holding_days: float
    avg_loss_holding_days: float
    sharpe_ratio: float | None
    sortino_ratio: float | None
    calmar_ratio: float | None
    day_trades_count: int
    top_symbol: str | None
    top_symbol_pnl_share_pct: float | None
    start_date: str | None
    end_date: str | None
    span_days: int
    currency: str

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        for key, value in data.items():
            if isinstance(value, float):
                data[key] = round(value, 4)
        return data


@dataclass(slots=True)
class AnalysisResult:
    """Complete output of a fillsheet analysis run."""

    title: str
    market: str
    matching_method: MatchingMethod
    currency: str
    metrics: PortfolioMetrics
    closed_trades: list[ClosedTrade] = field(default_factory=list)
    open_positions: list[OpenPosition] = field(default_factory=list)
    equity_curve: list[EquityPoint] = field(default_factory=list)
    by_symbol: list[SymbolMetrics] = field(default_factory=list)
    by_month: list[MonthlyMetrics] = field(default_factory=list)
    by_weekday: list[WeekdayMetrics] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "title": self.title,
            "market": self.market,
            "matching_method": self.matching_method,
            "currency": self.currency,
            "metrics": self.metrics.to_dict(),
            "closed_trades": [t.to_dict() for t in self.closed_trades],
            "open_positions": [p.to_dict() for p in self.open_positions],
            "equity_curve": [pt.to_dict() for pt in self.equity_curve],
            "by_symbol": [s.to_dict() for s in self.by_symbol],
            "by_month": [m.to_dict() for m in self.by_month],
            "by_weekday": [w.to_dict() for w in self.by_weekday],
            "warnings": list(self.warnings),
        }
