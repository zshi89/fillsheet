"""End-to-end CLI integration tests."""

from __future__ import annotations

import json
from pathlib import Path

from fillsheet.cli import main

EXAMPLES_DIR = Path(__file__).resolve().parent.parent / "examples"


def test_cli_taiwan_sample_full_outputs(tmp_path: Path) -> None:
    html_out = tmp_path / "tw.html"
    md_out = tmp_path / "tw.md"
    json_out = tmp_path / "tw.json"

    rc = main(
        [
            str(EXAMPLES_DIR / "tw_trades.csv"),
            "--market",
            "tw",
            "--discount",
            "0.6",
            "--capital",
            "1000000",
            "--lang",
            "zh",
            "-o",
            str(html_out),
            "--markdown",
            str(md_out),
            "--json",
            str(json_out),
            "--quiet",
        ]
    )
    assert rc == 0
    assert html_out.is_file()
    assert md_out.is_file()
    assert json_out.is_file()

    data = json.loads(json_out.read_text(encoding="utf-8"))
    assert data["currency"] == "TWD"
    assert data["metrics"]["closed_trades"] == 15
    assert data["metrics"]["open_positions_count"] == 1
    assert data["metrics"]["day_trades_count"] == 2
    assert data["metrics"]["total_tax"] > 0
    assert data["metrics"]["total_fees"] > 0


def test_cli_us_and_tradingview_samples(tmp_path: Path) -> None:
    rc_us = main(
        [
            str(EXAMPLES_DIR / "us_trades.csv"),
            "--market",
            "us",
            "--capital",
            "50000",
            "-o",
            str(tmp_path / "us.html"),
            "--quiet",
        ]
    )
    assert rc_us == 0
    assert (tmp_path / "us.html").is_file()

    rc_tv = main(
        [
            str(EXAMPLES_DIR / "tradingview_sample.csv"),
            "--adapter",
            "tradingview",
            "--symbol",
            "SPY",
            "--no-html",
            "--json",
            str(tmp_path / "tv.json"),
            "--quiet",
        ]
    )
    assert rc_tv == 0
    tv_data = json.loads((tmp_path / "tv.json").read_text(encoding="utf-8"))
    assert tv_data["metrics"]["closed_trades"] == 4


def test_cli_missing_file_returns_nonzero() -> None:
    assert main(["nonexistent_trades_file.csv", "--quiet"]) == 2
