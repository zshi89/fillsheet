"""Multi-format, encoding-aware CSV parsers for broker statements and backtest logs."""

from __future__ import annotations

import csv
import io
import re
from collections.abc import Mapping
from datetime import datetime
from pathlib import Path

from .fees import infer_tw_asset_type
from .models import AssetType, Fill, Side

# Supported encodings tried in order — handles UTF-8 BOM and Taiwan Big5/CP950 exports.
_ENCODINGS = ("utf-8-sig", "utf-8", "cp950", "big5", "gb18030", "latin-1")

# Normalized header aliases for generic & Taiwan broker CSVs.
_COLUMN_ALIASES: dict[str, tuple[str, ...]] = {
    "date": (
        "date",
        "datetime",
        "timestamp",
        "time",
        "trade_date",
        "tradedate",
        "exec_date",
        "execution_time",
        "date/time",
        "日期",
        "成交日期",
        "交易日期",
        "委託日期",
        "成交時間",
    ),
    "time_only": (
        "trade_time",
        "exec_time",
        "時間",
        "成交時間",
    ),
    "symbol": (
        "symbol",
        "ticker",
        "code",
        "stock",
        "stock_id",
        "stock_code",
        "instrument",
        "股票代號",
        "股號",
        "代號",
        "證券代號",
        "商品代碼",
        "標的",
        "股票",
    ),
    "side": (
        "side",
        "action",
        "type",
        "direction",
        "buy/sell",
        "bs",
        "買賣別",
        "買賣",
        "交易別",
        "類別",
        "方向",
    ),
    "quantity": (
        "quantity",
        "qty",
        "shares",
        "volume",
        "contracts",
        "amount",
        "size",
        "成交股數",
        "股數",
        "數量",
        "成交數量",
    ),
    "lots": (
        "lots",
        "張數",
        "成交張數",
    ),
    "price": (
        "price",
        "fill_price",
        "exec_price",
        "avg_price",
        "t. price",
        "trade_price",
        "成交價",
        "成交單價",
        "單價",
        "價格",
        "成交價格",
    ),
    "fee": (
        "fee",
        "fees",
        "commission",
        "comm/fee",
        "broker_fee",
        "手續費",
        "佣金",
    ),
    "tax": (
        "tax",
        "taxes",
        "sell_tax",
        "transaction_tax",
        "證交稅",
        "交易稅",
        "稅金",
        "稅",
    ),
    "currency": (
        "currency",
        "ccy",
        "幣別",
    ),
    "asset_type": (
        "asset_type",
        "asset",
        "security_type",
        "資產類型",
    ),
    "day_trade": (
        "day_trade",
        "daytrade",
        "is_day_trade",
        "當沖",
    ),
    "note": (
        "note",
        "notes",
        "memo",
        "comment",
        "signal",
        "tag",
        "strategy",
        "備註",
        "說明",
        "標籤",
    ),
}

_ROC_DATE_RE = re.compile(
    r"^\s*(?P<roc>\d{2,3})[./-](?P<m>\d{1,2})[./-](?P<d>\d{1,2})"
    r"(?:\s+(?P<h>\d{1,2}):(?P<min>\d{2})(?::(?P<s>\d{2}))?)?\s*$"
)
_COMPACT_DATE_RE = re.compile(r"^\s*(\d{4})(\d{2})(\d{2})\s*$")
_TW_CODE_IN_NAME_RE = re.compile(r"\b(\d{4,6}[A-Z]?)\b")

_DATE_FORMATS = (
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%d %H:%M",
    "%Y-%m-%dT%H:%M:%S",
    "%Y-%m-%dT%H:%M",
    "%Y-%m-%d",
    "%Y/%m/%d %H:%M:%S",
    "%Y/%m/%d %H:%M",
    "%Y/%m/%d",
    "%Y.%m.%d %H:%M:%S",
    "%Y.%m.%d",
    "%m/%d/%Y %H:%M:%S",
    "%m/%d/%Y %H:%M",
    "%m/%d/%Y",
    "%d-%b-%Y %H:%M:%S",
    "%d-%b-%Y",
    "%b %d, %Y %H:%M",
    "%b %d, %Y",
)


def read_text_auto(path: str | Path) -> str:
    """Read a CSV file trying UTF-8-BOM, UTF-8, Taiwan CP950/Big5, GB18030, and Latin-1."""
    raw = Path(path).read_bytes()
    for enc in _ENCODINGS:
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def parse_number(value: str | None) -> float | None:
    """Parse formatted numeric strings (commas, currency prefixes, accounting parentheses)."""
    if value is None:
        return None
    text = value.strip()
    if not text or text in ("-", "--", "N/A", "n/a", "null", "None"):
        return None
    negative = False
    if text.startswith("(") and text.endswith(")"):
        negative = True
        text = text[1:-1].strip()
    text = re.sub(r"(?i)^(NT\$|US\$|TWD|USD|\$|€|£|¥|\s)+", "", text)
    text = text.replace(",", "").replace(" ", "").rstrip("%")
    if not text:
        return None
    num = float(text)
    return -abs(num) if negative else num


def parse_datetime(value: str, time_part: str | None = None) -> datetime:
    """Parse ISO, US, slash, compact YYYYMMDD, or Taiwan ROC (民國年) date/datetime strings."""
    text = value.strip()
    if time_part and time_part.strip() and " " not in text and "T" not in text:
        text = f"{text} {time_part.strip()}"
    # Strip trailing timezone Z or +08:00 for clean local naive comparison
    text_clean = re.sub(r"([+-]\d{2}:?\d{2}|Z)$", "", text).strip()
    # Handle IBKR comma-separated datetime like "2026-03-10, 09:35:00"
    text_clean = text_clean.replace(", ", " ")

    # Compact YYYYMMDD
    m_compact = _COMPACT_DATE_RE.match(text_clean)
    if m_compact:
        return datetime(int(m_compact.group(1)), int(m_compact.group(2)), int(m_compact.group(3)))

    # Taiwan ROC calendar date (e.g. 115/03/15 -> 2026-03-15)
    m_roc = _ROC_DATE_RE.match(text_clean)
    if m_roc:
        roc_year = int(m_roc.group("roc"))
        if 50 <= roc_year <= 250:
            return datetime(
                roc_year + 1911,
                int(m_roc.group("m")),
                int(m_roc.group("d")),
                int(m_roc.group("h") or 0),
                int(m_roc.group("min") or 0),
                int(m_roc.group("s") or 0),
            )

    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(text_clean, fmt)
        except ValueError:
            continue

    try:
        return datetime.fromisoformat(text_clean)
    except ValueError as exc:
        raise ValueError(f"Unable to parse date/time value: {value!r}") from exc


def parse_side(value: str) -> tuple[Side, bool]:
    """Parse BUY/SELL side across English and Traditional Chinese broker labels.

    Returns ``(side, implied_day_trade)``.
    """
    raw = value.strip()
    upper = raw.upper()
    implied_dt = ("當沖" in raw) or ("DAY" in upper and "TRADE" in upper)

    buy_tokens = (
        "BUY",
        "B",
        "LONG",
        "BOT",
        "BOUGHT",
        "ENTRY LONG",
        "EXIT SHORT",
        "COVER",
        "買",
        "買進",
        "現買",
        "資買",
        "券買",
        "現股買進",
        "盤中零股買",
        "盤後零股買",
        "當沖買",
        "沖買",
    )
    sell_tokens = (
        "SELL",
        "S",
        "SHORT",
        "SLD",
        "SOLD",
        "EXIT LONG",
        "ENTRY SHORT",
        "賣",
        "賣出",
        "現賣",
        "資賣",
        "券賣",
        "現股賣出",
        "盤中零股賣",
        "盤後零股賣",
        "當沖賣",
        "沖賣",
    )

    if upper in buy_tokens or raw in buy_tokens:
        return "BUY", implied_dt
    if upper in sell_tokens or raw in sell_tokens:
        return "SELL", implied_dt

    # Substring fallback for labels like "現股買進(零股)" or "Sell to Close"
    if any(tok in raw for tok in ("買", "買進")) or upper.startswith(("BUY", "BOT", "ENTRY LONG", "EXIT SHORT")):
        return "BUY", implied_dt
    if any(tok in raw for tok in ("賣", "賣出")) or upper.startswith(("SELL", "SLD", "EXIT LONG", "ENTRY SHORT")):
        return "SELL", implied_dt

    raise ValueError(f"Unrecognized trade side: {value!r}")


def _parse_bool(value: str | None) -> bool | None:
    if value is None:
        return None
    text = value.strip().lower()
    if not text:
        return None
    if text in ("1", "true", "yes", "y", "是", "當沖"):
        return True
    if text in ("0", "false", "no", "n", "否"):
        return False
    return None


def _normalize_symbol(raw: str) -> str:
    text = raw.strip()
    # Handle Taiwan broker format like "2330 台積電" or "台積電(2330)"
    if any("\u4e00" <= ch <= "\u9fff" for ch in text):
        match = _TW_CODE_IN_NAME_RE.search(text)
        if match:
            return match.group(1).upper()
    return text.upper()


def _detect_adapter(text: str) -> str:
    """Auto-detect CSV adapter format from the header lines."""
    lines = [ln for ln in text.splitlines()[:25] if ln.strip()]
    if not lines:
        return "generic"

    first_lower = lines[0].lower()
    # TradingView Strategy Tester CSV
    if "trade #" in first_lower and ("type" in first_lower or "signal" in first_lower):
        return "tradingview"

    # Interactive Brokers Activity Statement multi-section CSV
    for ln in lines[:15]:
        if ln.startswith("Trades,Header,") or ln.startswith("Statement,Header,"):
            return "ibkr"

    return "generic"


def _resolve_columns(
    headers: list[str],
    column_map: Mapping[str, str] | None = None,
) -> dict[str, str]:
    """Map canonical field names to actual CSV header column names."""
    norm_to_orig: dict[str, str] = {}
    for h in headers:
        cleaned = h.strip().lstrip("\ufeff")
        norm_to_orig[cleaned.lower()] = h
        norm_to_orig[cleaned.lower().replace(" ", "_")] = h

    resolved: dict[str, str] = {}
    if column_map:
        for canonical, col_name in column_map.items():
            if col_name in headers:
                resolved[canonical] = col_name
            elif col_name.lower() in norm_to_orig:
                resolved[canonical] = norm_to_orig[col_name.lower()]
            else:
                raise ValueError(f"Mapped column {col_name!r} for {canonical!r} not found in CSV headers: {headers}")

    for canonical, aliases in _COLUMN_ALIASES.items():
        if canonical in resolved:
            continue
        for alias in aliases:
            if alias.lower() in norm_to_orig:
                # Avoid mapping date and time_only to the exact same column
                candidate = norm_to_orig[alias.lower()]
                if canonical == "time_only" and resolved.get("date") == candidate:
                    continue
                resolved[canonical] = candidate
                break

    return resolved


def _parse_generic_csv(
    text: str,
    *,
    market: str = "us",
    column_map: Mapping[str, str] | None = None,
) -> list[Fill]:
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise ValueError("CSV file has no header row.")

    col = _resolve_columns(list(reader.fieldnames), column_map)
    required = ["date", "symbol", "side", "price"]
    missing = [k for k in required if k not in col]
    if "quantity" not in col and "lots" not in col:
        missing.append("quantity")
    if missing:
        raise ValueError(
            f"Missing required column(s): {', '.join(missing)}. "
            f"Found headers: {list(reader.fieldnames)}"
        )

    fills: list[Fill] = []
    for row_idx, row in enumerate(reader, start=2):
        # Skip blank or summary footer rows
        if not any((v or "").strip() for v in row.values()):
            continue
        raw_symbol = (row.get(col["symbol"]) or "").strip()
        raw_date = (row.get(col["date"]) or "").strip()
        if not raw_symbol or not raw_date:
            continue
        if raw_symbol.lower() in ("total", "合計", "總計", "小計"):
            continue

        time_part = row.get(col["time_only"]) if "time_only" in col else None
        timestamp = parse_datetime(raw_date, time_part)
        symbol = _normalize_symbol(raw_symbol)
        side, implied_dt = parse_side(row.get(col["side"]) or "")

        qty: float | None = None
        if "quantity" in col:
            qty = parse_number(row.get(col["quantity"]))
        if (qty is None or qty == 0) and "lots" in col:
            lots = parse_number(row.get(col["lots"]))
            if lots is not None:
                qty = lots * 1000.0
        if qty is None or qty == 0:
            raise ValueError(f"Row {row_idx}: invalid or missing quantity.")
        qty = abs(qty)

        price = parse_number(row.get(col["price"]))
        if price is None or price <= 0:
            raise ValueError(f"Row {row_idx}: invalid or missing price.")

        fee = parse_number(row.get(col["fee"])) if "fee" in col else None
        if fee is not None:
            fee = abs(fee)
        tax = parse_number(row.get(col["tax"])) if "tax" in col else None
        if tax is not None:
            tax = abs(tax)

        currency = (row.get(col["currency"]) or "").strip().upper() if "currency" in col else ""
        note = (row.get(col["note"]) or "").strip() if "note" in col else ""

        raw_asset = (row.get(col["asset_type"]) or "").strip().lower() if "asset_type" in col else ""
        if raw_asset in ("stock", "etf", "bond_etf", "other"):
            asset_type: AssetType = raw_asset  # type: ignore[assignment]
        elif market.lower() == "tw":
            asset_type = infer_tw_asset_type(symbol)
        else:
            asset_type = "stock"

        explicit_dt = _parse_bool(row.get(col["day_trade"])) if "day_trade" in col else None
        day_trade = explicit_dt if explicit_dt is not None else (True if implied_dt else None)

        fills.append(
            Fill(
                timestamp=timestamp,
                symbol=symbol,
                side=side,
                quantity=qty,
                price=price,
                fee=fee,
                tax=tax,
                currency=currency,
                asset_type=asset_type,
                day_trade=day_trade,
                note=note,
                source_row=row_idx,
            )
        )

    return fills


def _parse_tradingview_csv(
    text: str,
    *,
    default_symbol: str = "STRATEGY",
    market: str = "us",
) -> list[Fill]:
    """Parse TradingView Strategy Tester 'List of Trades' CSV export."""
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise ValueError("TradingView CSV has no header row.")

    headers = list(reader.fieldnames)

    def find_col(prefixes: tuple[str, ...]) -> str | None:
        for h in headers:
            hl = h.strip().lower().lstrip("\ufeff")
            if any(hl == p or hl.startswith(p + " ") for p in prefixes):
                return h
        return None

    col_type = find_col(("type",))
    col_date = find_col(("date/time", "date", "time"))
    col_price = find_col(("price",))
    col_qty = find_col(("contracts", "quantity", "qty", "shares"))
    col_symbol = find_col(("symbol", "ticker"))
    col_signal = find_col(("signal",))
    col_comm = find_col(("commission", "fee"))

    if not all((col_type, col_date, col_price)):
        raise ValueError(
            f"Unrecognized TradingView CSV columns. Found: {headers}"
        )

    fills: list[Fill] = []
    for row_idx, row in enumerate(reader, start=2):
        raw_type = (row.get(col_type or "") or "").strip()
        raw_date = (row.get(col_date or "") or "").strip()
        if not raw_type or not raw_date:
            continue

        side, _ = parse_side(raw_type)
        timestamp = parse_datetime(raw_date)
        price = parse_number(row.get(col_price or ""))
        if price is None or price <= 0:
            continue

        qty = parse_number(row.get(col_qty)) if col_qty else 1.0
        qty = abs(qty) if qty and qty != 0 else 1.0

        symbol = _normalize_symbol(row.get(col_symbol) or default_symbol) if col_symbol else default_symbol
        fee = parse_number(row.get(col_comm)) if col_comm else None
        if fee is not None:
            fee = abs(fee)
        note = (row.get(col_signal) or raw_type).strip() if col_signal else raw_type
        asset_type: AssetType = infer_tw_asset_type(symbol) if market.lower() == "tw" else "stock"

        fills.append(
            Fill(
                timestamp=timestamp,
                symbol=symbol,
                side=side,
                quantity=qty,
                price=price,
                fee=fee,
                tax=None,
                asset_type=asset_type,
                note=note,
                source_row=row_idx,
            )
        )

    return fills


def _parse_ibkr_csv(text: str, *, market: str = "us") -> list[Fill]:
    """Parse Interactive Brokers (IBKR) Activity Statement CSV ('Trades' section)."""
    rows = list(csv.reader(io.StringIO(text)))
    trade_headers: list[str] | None = None
    fills: list[Fill] = []

    for row_idx, row in enumerate(rows, start=1):
        if len(row) < 4 or row[0].strip() != "Trades":
            continue
        discriminator = row[1].strip()
        if discriminator == "Header":
            trade_headers = [c.strip() for c in row]
            continue
        if discriminator != "Data" or trade_headers is None:
            continue

        record = dict(zip(trade_headers, row, strict=False))
        data_disc = record.get("DataDiscriminator", "Order").strip()
        if data_disc not in ("Order", "Trade", ""):
            continue

        symbol = (record.get("Symbol") or "").strip().upper()
        raw_dt = (record.get("Date/Time") or "").strip()
        qty = parse_number(record.get("Quantity"))
        price = parse_number(record.get("T. Price"))
        if not symbol or not raw_dt or qty is None or qty == 0 or price is None or price <= 0:
            continue

        side: Side = "BUY" if qty > 0 else "SELL"
        fee = parse_number(record.get("Comm/Fee"))
        if fee is not None:
            fee = abs(fee)
        currency = (record.get("Currency") or "USD").strip().upper()
        note = (record.get("Code") or "").strip()
        asset_type: AssetType = infer_tw_asset_type(symbol) if market.lower() == "tw" else "stock"

        fills.append(
            Fill(
                timestamp=parse_datetime(raw_dt),
                symbol=symbol,
                side=side,
                quantity=abs(qty),
                price=price,
                fee=fee,
                tax=None,
                currency=currency,
                asset_type=asset_type,
                note=note,
                source_row=row_idx,
            )
        )

    return fills


def parse_csv_text(
    text: str,
    *,
    adapter: str = "auto",
    market: str = "us",
    column_map: Mapping[str, str] | None = None,
    default_symbol: str = "STRATEGY",
) -> list[Fill]:
    """Parse raw CSV text into normalized ``Fill`` records sorted chronologically."""
    resolved_adapter = _detect_adapter(text) if adapter == "auto" else adapter.strip().lower()

    if resolved_adapter in ("generic", "tw_broker", "tw"):
        fills = _parse_generic_csv(text, market=market, column_map=column_map)
    elif resolved_adapter == "tradingview":
        fills = _parse_tradingview_csv(text, default_symbol=default_symbol, market=market)
    elif resolved_adapter == "ibkr":
        fills = _parse_ibkr_csv(text, market=market)
    else:
        raise ValueError(
            f"Unsupported CSV adapter: {adapter!r}. Choose from 'auto', 'generic', 'tradingview', 'ibkr'."
        )

    # Stable chronological sort (preserves source row ordering for identical timestamps)
    fills.sort(key=lambda f: (f.timestamp, f.source_row))
    return fills


def load_fills_csv(
    path: str | Path,
    *,
    adapter: str = "auto",
    market: str = "us",
    column_map: Mapping[str, str] | None = None,
    default_symbol: str = "STRATEGY",
) -> list[Fill]:
    """Load and parse a trade fill CSV file from disk (auto-detects UTF-8/Big5 encoding)."""
    text = read_text_auto(path)
    return parse_csv_text(
        text,
        adapter=adapter,
        market=market,
        column_map=column_map,
        default_symbol=default_symbol,
    )
