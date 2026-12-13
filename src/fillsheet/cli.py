"""Command-line interface for fillsheet."""

from __future__ import annotations

import argparse
import json
import sys
import webbrowser
from pathlib import Path

from . import __version__, analyze_csv
from .report_html import render_html
from .report_text import render_json, render_markdown, render_terminal


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="fillsheet",
        description=(
            "Zero-dependency, 100% local trade journal & backtest tearsheet generator. "
            "Turn broker or backtest CSVs into interactive offline HTML performance reports."
        ),
    )
    parser.add_argument("csv_file", help="Path to trade fill CSV file (UTF-8 or Big5/CP950).")
    parser.add_argument(
        "-o",
        "--output",
        default="fillsheet_report.html",
        help="Path for generated interactive HTML report (default: fillsheet_report.html).",
    )
    parser.add_argument(
        "--no-html",
        action="store_true",
        help="Skip writing the HTML report file (print terminal summary / optional JSON/Markdown only).",
    )
    parser.add_argument(
        "--market",
        default="us",
        choices=("tw", "us", "us-ibkr", "zero", "custom"),
        help="Fee & tax preset: tw (Taiwan), us (0-comm), us-ibkr, zero, or custom (default: us).",
    )
    parser.add_argument(
        "--discount",
        type=float,
        default=None,
        help="Broker commission discount multiplier for --market tw (e.g., 0.6 for 6折, 0.28 for 2.8折).",
    )
    parser.add_argument("--fee-rate", type=float, default=None, help="Custom commission rate (e.g., 0.001425).")
    parser.add_argument("--flat-fee", type=float, default=None, help="Custom flat commission per fill.")
    parser.add_argument("--per-share-fee", type=float, default=None, help="Custom per-share commission.")
    parser.add_argument("--min-fee", type=float, default=None, help="Custom minimum commission per fill.")
    parser.add_argument("--sell-tax-rate", type=float, default=None, help="Custom sell transaction tax rate.")
    parser.add_argument("--currency", default=None, help="Override currency code (e.g., TWD, USD).")
    parser.add_argument(
        "--capital",
        type=float,
        default=None,
        help="Initial account capital to unlock Return %%, CAGR, Max DD %%, Sharpe, Sortino, and Calmar.",
    )
    parser.add_argument(
        "--method",
        default="fifo",
        choices=("fifo", "average"),
        help="Position matching method: fifo or average (default: fifo).",
    )
    parser.add_argument(
        "--adapter",
        default="auto",
        choices=("auto", "generic", "tradingview", "ibkr"),
        help="CSV format adapter (default: auto).",
    )
    parser.add_argument(
        "--column-map",
        default=None,
        help="Path to JSON file mapping canonical fields (date, symbol, side, quantity, price, fee, tax) to CSV headers.",
    )
    parser.add_argument(
        "--symbol",
        default="STRATEGY",
        help="Default symbol name when CSV has no symbol column (e.g., TradingView exports).",
    )
    parser.add_argument(
        "--recalculate-fees",
        action="store_true",
        help="Ignore fee/tax columns in CSV and recalculate using the selected market fee model.",
    )
    parser.add_argument(
        "--no-day-trade-detect",
        action="store_true",
        help="Disable automatic same-day day-trade tax detection.",
    )
    parser.add_argument(
        "--title",
        default=None,
        help="Custom title displayed on the report header.",
    )
    parser.add_argument(
        "--lang",
        default="en",
        choices=("en", "zh"),
        help="Report UI language: en (English) or zh (Traditional Chinese).",
    )
    parser.add_argument("--markdown", default=None, help="Write a Markdown summary report to this path.")
    parser.add_argument("--json", dest="json_out", default=None, help="Write full JSON analysis output to this path.")
    parser.add_argument("--quiet", action="store_true", help="Suppress terminal summary output.")
    parser.add_argument("--open", dest="open_browser", action="store_true", help="Open generated HTML report in browser.")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    csv_path = Path(args.csv_file)
    if not csv_path.is_file():
        print(f"Error: CSV file not found: {csv_path}", file=sys.stderr)
        return 2

    column_map = None
    if args.column_map:
        map_path = Path(args.column_map)
        if not map_path.is_file():
            print(f"Error: column map JSON file not found: {map_path}", file=sys.stderr)
            return 2
        column_map = json.loads(map_path.read_text(encoding="utf-8"))

    title = args.title or f"{csv_path.stem} — Trading Performance Audit"

    try:
        result = analyze_csv(
            csv_path,
            title=title,
            adapter=args.adapter,
            market=args.market,
            discount=args.discount,
            fee_rate=args.fee_rate,
            flat_fee=args.flat_fee,
            per_share_fee=args.per_share_fee,
            min_fee=args.min_fee,
            sell_tax_rate=args.sell_tax_rate,
            currency=args.currency,
            matching_method=args.method,
            initial_capital=args.capital,
            recalculate_fees=args.recalculate_fees,
            auto_detect_day_trade=not args.no_day_trade_detect,
            column_map=column_map,
            default_symbol=args.symbol,
        )
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    if not args.quiet:
        print(render_terminal(result))

    if not args.no_html:
        out_path = Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(render_html(result, lang=args.lang), encoding="utf-8")
        if not args.quiet:
            print(f"HTML tearsheet saved to: {out_path.resolve()}")
        if args.open_browser:
            webbrowser.open(out_path.resolve().as_uri())

    if args.markdown:
        md_path = Path(args.markdown)
        md_path.parent.mkdir(parents=True, exist_ok=True)
        md_path.write_text(render_markdown(result), encoding="utf-8")
        if not args.quiet:
            print(f"Markdown report saved to: {md_path.resolve()}")

    if args.json_out:
        json_path = Path(args.json_out)
        json_path.parent.mkdir(parents=True, exist_ok=True)
        json_path.write_text(render_json(result), encoding="utf-8")
        if not args.quiet:
            print(f"JSON output saved to: {json_path.resolve()}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
