"""Position matching engine (FIFO and Average-Cost) with realistic fee/tax allocation."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from datetime import datetime

from .fees import FeeModel
from .models import ClosedTrade, Direction, Fill, MatchingMethod, OpenPosition

_EPS = 1e-9


@dataclass(slots=True)
class _OpenLot:
    """Internal representation of an open inventory lot."""

    direction: Direction
    timestamp: datetime
    quantity: float
    price: float
    fee_per_share: float
    tax_per_share: float
    day_trade_hint: bool | None
    note: str


@dataclass(slots=True)
class _AvgPosition:
    """Internal representation of a single weighted-average open position."""

    direction: Direction
    quantity: float
    total_cost: float
    total_fees: float
    total_tax: float
    first_entry_time: datetime
    last_entry_time: datetime
    weighted_epoch_sum: float
    day_trade_hint: bool | None
    note: str


def _fill_direction(fill: Fill) -> Direction:
    return "LONG" if fill.side == "BUY" else "SHORT"


def _resolve_fill_fee(fill: Fill, fee_model: FeeModel, recalculate_fees: bool) -> float:
    if not recalculate_fees and fill.fee is not None:
        return fill.fee
    return fee_model.compute_fee(fill)


def _resolve_opening_tax(fill: Fill, fee_model: FeeModel, recalculate_fees: bool) -> float:
    """Tax charged on an opening fill (applicable when SELL opens a SHORT position)."""
    if fill.side != "SELL":
        return 0.0
    if not recalculate_fees and fill.tax is not None:
        return fill.tax
    return fee_model.compute_tax(fill, is_day_trade=bool(fill.day_trade))


def _resolve_closing_tax(
    fill: Fill,
    matched_qty: float,
    total_fill_qty: float,
    fee_model: FeeModel,
    is_day_trade: bool,
    recalculate_fees: bool,
) -> float:
    """Tax charged on the closing slice of a fill (applicable on SELL closing LONG)."""
    if fill.side != "SELL":
        return 0.0
    if not recalculate_fees and fill.tax is not None:
        return fill.tax * (matched_qty / total_fill_qty)
    return fee_model.compute_tax(
        fill,
        is_day_trade=is_day_trade,
        quantity_override=matched_qty,
    )


def _build_closed_trade(
    *,
    trade_id: int,
    symbol: str,
    direction: Direction,
    entry_time: datetime,
    exit_time: datetime,
    quantity: float,
    entry_price: float,
    exit_price: float,
    entry_fee: float,
    exit_fee: float,
    tax: float,
    is_day_trade: bool,
    note: str,
) -> ClosedTrade:
    if direction == "LONG":
        gross_pnl = (exit_price - entry_price) * quantity
    else:
        gross_pnl = (entry_price - exit_price) * quantity

    net_pnl = gross_pnl - entry_fee - exit_fee - tax
    cost_basis = entry_price * quantity
    return_pct = (net_pnl / cost_basis * 100.0) if cost_basis > _EPS else 0.0
    holding_days = max(0.0, (exit_time - entry_time).total_seconds() / 86400.0)

    return ClosedTrade(
        trade_id=trade_id,
        symbol=symbol,
        direction=direction,
        entry_time=entry_time,
        exit_time=exit_time,
        quantity=quantity,
        entry_price=entry_price,
        exit_price=exit_price,
        entry_fee=entry_fee,
        exit_fee=exit_fee,
        tax=tax,
        gross_pnl=gross_pnl,
        net_pnl=net_pnl,
        return_pct=return_pct,
        holding_days=holding_days,
        is_day_trade=is_day_trade,
        note=note,
    )


def _combine_notes(entry_note: str, exit_note: str) -> str:
    parts = [p for p in (entry_note.strip(), exit_note.strip()) if p]
    if not parts:
        return ""
    if len(parts) == 2 and parts[0] == parts[1]:
        return parts[0]
    return " | ".join(parts)


def match_fills(
    fills: list[Fill],
    *,
    fee_model: FeeModel,
    method: MatchingMethod = "fifo",
    recalculate_fees: bool = False,
    auto_detect_day_trade: bool = True,
) -> tuple[list[ClosedTrade], list[OpenPosition], list[str]]:
    """Match fills into closed round-trip trades and remaining open positions.

    Supports both ``fifo`` (First-In-First-Out) and ``average`` (weighted average cost),
    long & short trades, partial fills, scaling in/out, and position reversals.
    """
    if method not in ("fifo", "average"):
        raise ValueError(f"Unsupported matching method: {method!r}. Use 'fifo' or 'average'.")

    ordered = sorted(fills, key=lambda f: (f.timestamp, f.source_row))
    if method == "fifo":
        return _match_fifo(
            ordered,
            fee_model=fee_model,
            recalculate_fees=recalculate_fees,
            auto_detect_day_trade=auto_detect_day_trade,
        )
    return _match_average(
        ordered,
        fee_model=fee_model,
        recalculate_fees=recalculate_fees,
        auto_detect_day_trade=auto_detect_day_trade,
    )


def _match_fifo(
    fills: list[Fill],
    *,
    fee_model: FeeModel,
    recalculate_fees: bool,
    auto_detect_day_trade: bool,
) -> tuple[list[ClosedTrade], list[OpenPosition], list[str]]:
    books: dict[str, deque[_OpenLot]] = {}
    closed_trades: list[ClosedTrade] = []
    warnings: list[str] = []
    next_id = 1

    for fill in fills:
        queue = books.setdefault(fill.symbol, deque())
        fill_dir = _fill_direction(fill)
        fill_fee = _resolve_fill_fee(fill, fee_model, recalculate_fees)
        fee_per_share = fill_fee / fill.quantity
        remaining = fill.quantity

        # Close existing opposite-direction lots first (FIFO).
        while remaining > _EPS and queue and queue[0].direction != fill_dir:
            lot = queue[0]
            matched_qty = min(remaining, lot.quantity)

            same_day = lot.timestamp.date() == fill.timestamp.date()
            if fill.day_trade is not None:
                is_day_trade = fill.day_trade
            elif lot.day_trade_hint is not None:
                is_day_trade = lot.day_trade_hint
            else:
                is_day_trade = auto_detect_day_trade and same_day

            entry_fee = lot.fee_per_share * matched_qty
            exit_fee = fee_per_share * matched_qty
            entry_tax = lot.tax_per_share * matched_qty
            exit_tax = _resolve_closing_tax(
                fill,
                matched_qty,
                fill.quantity,
                fee_model,
                is_day_trade,
                recalculate_fees,
            )

            # For Taiwan short day-trades (先賣後買), the opening SELL tax may be halved if auto-calculated.
            if (
                lot.direction == "SHORT"
                and is_day_trade
                and fee_model.day_trade_sell_tax_rate is not None
                and fee_model.sell_tax_rate > 0
                and entry_tax > 0
                and (recalculate_fees or fill.tax is None)
            ):
                ratio = fee_model.day_trade_sell_tax_rate / fee_model.sell_tax_rate
                if ratio < 1.0:
                    entry_tax = round(entry_tax * ratio, 4)

            closed_trades.append(
                _build_closed_trade(
                    trade_id=next_id,
                    symbol=fill.symbol,
                    direction=lot.direction,
                    entry_time=lot.timestamp,
                    exit_time=fill.timestamp,
                    quantity=matched_qty,
                    entry_price=lot.price,
                    exit_price=fill.price,
                    entry_fee=entry_fee,
                    exit_fee=exit_fee,
                    tax=entry_tax + exit_tax,
                    is_day_trade=is_day_trade,
                    note=_combine_notes(lot.note, fill.note),
                )
            )
            next_id += 1

            lot.quantity -= matched_qty
            remaining -= matched_qty
            if lot.quantity <= _EPS:
                queue.popleft()

        # Any remaining quantity opens a new lot in the fill's direction.
        if remaining > _EPS:
            if fill_dir == "SHORT" and len(queue) == 0 and remaining < fill.quantity - _EPS:
                warnings.append(
                    f"{fill.symbol} on {fill.timestamp.date()}: fill reversed position from LONG to SHORT."
                )
            opening_tax_total = _resolve_opening_tax(fill, fee_model, recalculate_fees)
            tax_per_share = opening_tax_total / fill.quantity if opening_tax_total > 0 else 0.0
            queue.append(
                _OpenLot(
                    direction=fill_dir,
                    timestamp=fill.timestamp,
                    quantity=remaining,
                    price=fill.price,
                    fee_per_share=fee_per_share,
                    tax_per_share=tax_per_share,
                    day_trade_hint=fill.day_trade,
                    note=fill.note,
                )
            )

    open_positions: list[OpenPosition] = []
    for symbol, queue in sorted(books.items()):
        if not queue:
            continue
        total_qty = sum(lot.quantity for lot in queue)
        if total_qty <= _EPS:
            continue
        total_cost = sum(lot.quantity * lot.price for lot in queue)
        total_fees = sum(lot.fee_per_share * lot.quantity for lot in queue)
        open_positions.append(
            OpenPosition(
                symbol=symbol,
                direction=queue[0].direction,
                quantity=total_qty,
                avg_entry_price=total_cost / total_qty,
                cost_basis=total_cost,
                accumulated_fees=total_fees,
                first_entry_time=min(lot.timestamp for lot in queue),
                last_entry_time=max(lot.timestamp for lot in queue),
            )
        )

    closed_trades.sort(key=lambda t: (t.exit_time, t.trade_id))
    return closed_trades, open_positions, warnings


def _match_average(
    fills: list[Fill],
    *,
    fee_model: FeeModel,
    recalculate_fees: bool,
    auto_detect_day_trade: bool,
) -> tuple[list[ClosedTrade], list[OpenPosition], list[str]]:
    positions: dict[str, _AvgPosition] = {}
    closed_trades: list[ClosedTrade] = []
    warnings: list[str] = []
    next_id = 1

    for fill in fills:
        fill_dir = _fill_direction(fill)
        fill_fee = _resolve_fill_fee(fill, fee_model, recalculate_fees)
        fee_per_share = fill_fee / fill.quantity
        remaining = fill.quantity

        pos = positions.get(fill.symbol)
        if pos is not None and pos.direction != fill_dir:
            matched_qty = min(remaining, pos.quantity)
            ratio = matched_qty / pos.quantity
            avg_price = pos.total_cost / pos.quantity
            avg_epoch = pos.weighted_epoch_sum / pos.quantity
            avg_entry_time = datetime.fromtimestamp(avg_epoch)

            same_day = pos.last_entry_time.date() == fill.timestamp.date() and pos.first_entry_time.date() == fill.timestamp.date()
            if fill.day_trade is not None:
                is_day_trade = fill.day_trade
            elif pos.day_trade_hint is not None:
                is_day_trade = pos.day_trade_hint
            else:
                is_day_trade = auto_detect_day_trade and same_day

            entry_fee = pos.total_fees * ratio
            exit_fee = fee_per_share * matched_qty
            entry_tax = pos.total_tax * ratio
            exit_tax = _resolve_closing_tax(
                fill,
                matched_qty,
                fill.quantity,
                fee_model,
                is_day_trade,
                recalculate_fees,
            )

            closed_trades.append(
                _build_closed_trade(
                    trade_id=next_id,
                    symbol=fill.symbol,
                    direction=pos.direction,
                    entry_time=avg_entry_time,
                    exit_time=fill.timestamp,
                    quantity=matched_qty,
                    entry_price=avg_price,
                    exit_price=fill.price,
                    entry_fee=entry_fee,
                    exit_fee=exit_fee,
                    tax=entry_tax + exit_tax,
                    is_day_trade=is_day_trade,
                    note=_combine_notes(pos.note, fill.note),
                )
            )
            next_id += 1

            pos.quantity -= matched_qty
            pos.total_cost -= avg_price * matched_qty
            pos.total_fees -= entry_fee
            pos.total_tax -= entry_tax
            pos.weighted_epoch_sum -= avg_epoch * matched_qty
            remaining -= matched_qty

            if pos.quantity <= _EPS:
                del positions[fill.symbol]
                pos = None

        if remaining > _EPS:
            opening_tax = _resolve_opening_tax(fill, fee_model, recalculate_fees) * (remaining / fill.quantity)
            opening_fee = fee_per_share * remaining
            ts_epoch = fill.timestamp.timestamp()
            if pos is None:
                positions[fill.symbol] = _AvgPosition(
                    direction=fill_dir,
                    quantity=remaining,
                    total_cost=remaining * fill.price,
                    total_fees=opening_fee,
                    total_tax=opening_tax,
                    first_entry_time=fill.timestamp,
                    last_entry_time=fill.timestamp,
                    weighted_epoch_sum=ts_epoch * remaining,
                    day_trade_hint=fill.day_trade,
                    note=fill.note,
                )
            else:
                pos.quantity += remaining
                pos.total_cost += remaining * fill.price
                pos.total_fees += opening_fee
                pos.total_tax += opening_tax
                pos.last_entry_time = max(pos.last_entry_time, fill.timestamp)
                pos.weighted_epoch_sum += ts_epoch * remaining
                if fill.note:
                    pos.note = _combine_notes(pos.note, fill.note)

    open_positions = [
        OpenPosition(
            symbol=symbol,
            direction=pos.direction,
            quantity=pos.quantity,
            avg_entry_price=pos.total_cost / pos.quantity,
            cost_basis=pos.total_cost,
            accumulated_fees=pos.total_fees,
            first_entry_time=pos.first_entry_time,
            last_entry_time=pos.last_entry_time,
        )
        for symbol, pos in sorted(positions.items())
        if pos.quantity > _EPS
    ]

    closed_trades.sort(key=lambda t: (t.exit_time, t.trade_id))
    return closed_trades, open_positions, warnings
