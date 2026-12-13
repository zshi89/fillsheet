"""Unit tests for HTML, Markdown, JSON, and Terminal report renderers."""

from __future__ import annotations

import json
from datetime import datetime

from fillsheet.analytics import analyze_fills
from fillsheet.models import Fill
from fillsheet.report_html import render_html
from fillsheet.report_text import render_json, render_markdown, render_terminal


def _sample_result():
    fills = [
        Fill(datetime(2026, 1, 5), "2330", "BUY", 1000, 1000.0, note="Breakout </script><script>alert(1)</script>"),
        Fill(datetime(2026, 1, 20), "2330", "SELL", 1000, 1080.0, note="Target"),
    ]
    return analyze_fills(fills, title="TW <Audit> Test", market="tw", discount=0.6, initial_capital=1_000_000.0)


def test_html_is_offline_self_contained_and_xss_safe() -> None:
    result = _sample_result()
    html_en = render_html(result, lang="en")
    assert "<!DOCTYPE html>" in html_en
    assert "http://" not in html_en
    assert "https://" not in html_en
    assert "<title>TW &lt;Audit&gt; Test — fillsheet</title>" in html_en
    # Script break-out must be escaped
    assert "</script><script>alert(1)</script>" not in html_en
    assert "<\\/script>" in html_en

    html_zh = render_html(result, lang="zh")
    assert "100% 本機離線運算" in html_zh
    assert "已實現淨損益" in html_zh


def test_markdown_json_and_terminal_outputs() -> None:
    result = _sample_result()

    md = render_markdown(result)
    assert "# TW <Audit> Test" in md
    assert "`2330`" in md
    assert "Cost Drag" in md

    parsed = json.loads(render_json(result))
    assert parsed["currency"] == "TWD"
    assert parsed["metrics"]["closed_trades"] == 1

    term = render_terminal(result)
    assert "2330" in term
    assert "NT$" in term
