"""Unit tests for multi-format and multi-encoding CSV parsers."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pytest

from fillsheet.parsers import (
    load_fills_csv,
    parse_csv_text,
    parse_datetime,
    parse_number,
    parse_side,
)


def test_parse_datetime_formats_including_roc() -> None:
    assert parse_datetime("2026-03-15 09:30:00") == datetime(2026, 3, 15, 9, 30, 0)
    assert parse_datetime("2026/03/15") == datetime(2026, 3, 15, 0, 0)
    assert parse_datetime("20260315") == datetime(2026, 3, 15, 0, 0)
    assert parse_datetime("03/15/2026") == datetime(2026, 3, 15, 0, 0)
    # Taiwan ROC year 115 -> 2026
    assert parse_datetime("115/03/15") == datetime(2026, 3, 15, 0, 0)
    assert parse_datetime("115-03-15 13:25") == datetime(2026, 3, 15, 13, 25)


def test_parse_number_cleaning() -> None:
    assert parse_number("NT$1,234.50") == 1234.5
    assert parse_number("$2,500") == 2500.0
    assert parse_number("(45.25)") == -45.25
    assert parse_number("--") is None
    assert parse_number("") is None


def test_parse_side_english_and_chinese() -> None:
    assert parse_side("BUY") == ("BUY", False)
    assert parse_side("現買") == ("BUY", False)
    assert parse_side("盤中零股買") == ("BUY", False)
    assert parse_side("當沖賣") == ("SELL", True)
    assert parse_side("Exit Long") == ("SELL", False)
    assert parse_side("Entry Short") == ("SELL", False)
    with pytest.raises(ValueError):
        parse_side("HOLD")


def test_parse_taiwan_broker_big5_csv_with_lots_and_roc_dates(tmp_path: Path) -> None:
    csv_text = (
        "成交日期,股票代號,買賣別,張數,成交單價,手續費,交易稅,備註\n"
        "115/02/10,2330 台積電,現買,2,1050,1795,0,突破進場\n"
        "115/02/18,2330 台積電,現賣,2,1100,1881,6600,停利\n"
        "合計,,,,,,,\n"
    )
    path = tmp_path / "tw_broker_big5.csv"
    path.write_bytes(csv_text.encode("cp950"))

    fills = load_fills_csv(path, market="tw")
    assert len(fills) == 2
    assert fills[0].symbol == "2330"
    assert fills[0].timestamp == datetime(2026, 2, 10, 0, 0)
    assert fills[0].side == "BUY"
    assert fills[0].quantity == 2000.0
    assert fills[0].fee == 1795.0
    assert fills[1].side == "SELL"
    assert fills[1].tax == 6600.0


def test_parse_tradingview_auto_detect() -> None:
    tv_csv = (
        "Trade #,Type,Signal,Date/Time,Price USD,Contracts,Profit USD\n"
        "1,Entry Long,Breakout,2026-01-05 09:30,100.0,10,0\n"
        "1,Exit Long,Stop,2026-01-08 15:00,108.5,10,85\n"
    )
    fills = parse_csv_text(tv_csv, adapter="auto", default_symbol="QQQ")
    assert len(fills) == 2
    assert fills[0].symbol == "QQQ"
    assert fills[0].side == "BUY"
    assert fills[1].side == "SELL"
    assert fills[1].price == 108.5


def test_parse_ibkr_activity_statement_auto_detect() -> None:
    ibkr_csv = (
        "Statement,Header,Field Name,Field Value\n"
        "Statement,Data,BrokerName,Interactive Brokers\n"
        "Trades,Header,DataDiscriminator,Asset Category,Currency,Symbol,Date/Time,Quantity,T. Price,Comm/Fee,Code\n"
        "Trades,Data,Order,Stocks,USD,NVDA,\"2026-04-01, 09:35:00\",50,140.00,-1.00,O\n"
        "Trades,Data,Order,Stocks,USD,NVDA,\"2026-04-10, 15:10:00\",-50,155.00,-1.05,C\n"
        "Trades,Data,SubTotal,Stocks,USD,NVDA,,0,,,\n"
    )
    fills = parse_csv_text(ibkr_csv, adapter="auto")
    assert len(fills) == 2
    assert fills[0].symbol == "NVDA"
    assert fills[0].side == "BUY"
    assert fills[0].quantity == 50.0
    assert fills[0].fee == 1.0
    assert fills[1].side == "SELL"
    assert fills[1].fee == 1.05


def test_custom_column_mapping() -> None:
    csv_text = "ExecDay,TickerCode,Dir,Shs,Px\n2026-05-01,MSFT,B,10,420\n2026-05-05,MSFT,S,10,440\n"
    col_map = {
        "date": "ExecDay",
        "symbol": "TickerCode",
        "side": "Dir",
        "quantity": "Shs",
        "price": "Px",
    }
    fills = parse_csv_text(csv_text, column_map=col_map)
    assert len(fills) == 2
    assert fills[0].symbol == "MSFT"
    assert fills[1].price == 440.0
