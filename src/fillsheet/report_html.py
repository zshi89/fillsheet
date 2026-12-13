"""Self-contained, 100% offline interactive HTML tearsheet generator (zero CDN dependencies)."""

from __future__ import annotations

import html
import json

from .models import AnalysisResult

_LABELS: dict[str, dict[str, str]] = {
    "en": {
        "privacy": "100% Local & Offline · Zero Cloud Upload",
        "theme_btn": "Toggle Theme",
        "print_btn": "Print / Save PDF",
        "net_pnl": "Net Realized P&L",
        "win_rate": "Win Rate",
        "max_dd": "Max Drawdown",
        "cost_drag": "Fees & Tax Drag",
        "expectancy": "Expectancy / Trade",
        "risk_ratios": "Sharpe / Sortino / Calmar",
        "equity_title": "Equity Curve (Net vs Gross P&L)",
        "equity_sub": "Compare net realized equity against gross P&L before fees & taxes",
        "dd_title": "Underwater Drawdown",
        "dd_sub": "Peak-to-trough realized drawdown after each closed trade",
        "monthly_title": "Monthly Performance Heatmap",
        "monthly_sub": "Realized net P&L (and monthly return %) grouped by exit month",
        "symbol_title": "P&L Attribution by Symbol",
        "symbol_sub": "Net P&L contribution across traded tickers",
        "scatter_title": "Holding Period vs Return %",
        "scatter_sub": "Spot whether losers are held longer than winners",
        "weekday_title": "Performance by Exit Weekday",
        "weekday_sub": "Net P&L and win rate by day of week",
        "cost_title": "Cost Audit & Holding Behavior",
        "trades_title": "Closed Trades Ledger",
        "open_title": "Open Positions (Unmatched)",
        "search_ph": "Search symbol or note...",
        "all": "All",
        "winners": "Winners",
        "losers": "Losers",
        "longs": "Long",
        "shorts": "Short",
        "daytrades": "Day Trades",
        "no_trades": "No closed round-trip trades were matched in this dataset.",
        "capital_hint": "Tip: pass --capital to enable Return %, CAGR, Max DD %, Sharpe, and Sortino.",
    },
    "zh": {
        "privacy": "100% 本機離線運算 · 資料絕不上雲",
        "theme_btn": "切換深淺主題",
        "print_btn": "列印 / 存成 PDF",
        "net_pnl": "已實現淨損益",
        "win_rate": "勝率",
        "max_dd": "最大回撤 (MDD)",
        "cost_drag": "手續費與稅金耗損",
        "expectancy": "單筆期望值",
        "risk_ratios": "Sharpe / Sortino / Calmar",
        "equity_title": "資產權益曲線（淨損益 vs 稅費前毛損益）",
        "equity_sub": "實線為扣除真實手續費與證交稅後的淨損益，虛線為稅費前毛損益",
        "dd_title": "水下回撤曲線 (Underwater Drawdown)",
        "dd_sub": "每筆平倉後相對於歷史高點的回撤幅度",
        "monthly_title": "月度績效熱力圖",
        "monthly_sub": "依平倉月份彙整的已實現淨損益與月報酬率",
        "symbol_title": "各標的損益貢獻",
        "symbol_sub": "各檔股票／ETF 的淨損益表現排行",
        "scatter_title": "持有天數 vs 單筆報酬率 (%)",
        "scatter_sub": "檢視是否有「賺錢抱不住、虧損抱太久」的交易習慣",
        "weekday_title": "平倉星期別績效",
        "weekday_sub": "依週一至週五統計淨損益與勝率",
        "cost_title": "交易成本拆解與持倉統計",
        "trades_title": "已平倉交易明細",
        "open_title": "未平倉部位（庫存）",
        "search_ph": "搜尋股票代號或備註...",
        "all": "全部",
        "winners": "獲利",
        "losers": "虧損",
        "longs": "作多",
        "shorts": "放空",
        "daytrades": "當沖",
        "no_trades": "目前資料中沒有已配對完成的平倉交易。",
        "capital_hint": "提示：加上 --capital 參數可計算總報酬率、年化報酬 (CAGR)、最大回撤 % 與 Sharpe/Sortino。",
    },
}


def _safe_json_for_script(payload: dict) -> str:
    """Safely embed JSON inside an HTML <script> tag without breaking out of </script>."""
    return (
        json.dumps(payload, ensure_ascii=False)
        .replace("</", "<\\/")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def render_html(result: AnalysisResult, *, lang: str = "en") -> str:
    """Generate a single self-contained, 100% offline interactive HTML tearsheet."""
    locale = lang.lower() if lang.lower() in _LABELS else "en"
    labels = _LABELS[locale]
    data_json = _safe_json_for_script({"result": result.to_dict(), "labels": labels, "lang": locale})
    safe_title = html.escape(result.title)

    return f"""<!DOCTYPE html>
<html lang="{locale}" data-theme="light">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>{safe_title} — fillsheet</title>
<style>
  :root {{
    --bg: #f6f8fb;
    --surface: #ffffff;
    --surface-2: #f1f5f9;
    --border: #e2e8f0;
    --text: #0f172a;
    --muted: #64748b;
    --accent: #2563eb;
    --accent-soft: rgba(37, 99, 235, 0.12);
    --green: #059669;
    --green-soft: rgba(5, 150, 105, 0.13);
    --red: #dc2626;
    --red-soft: rgba(220, 38, 38, 0.13);
    --amber: #d97706;
    --amber-soft: rgba(217, 119, 6, 0.14);
    --grid: #e2e8f0;
    --shadow: 0 1px 3px rgba(15, 23, 42, 0.06), 0 1px 2px rgba(15, 23, 42, 0.04);
    --radius: 12px;
    --mono: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", monospace;
    --sans: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Noto Sans TC", "PingFang TC", sans-serif;
  }}
  [data-theme="dark"] {{
    --bg: #0b1120;
    --surface: #111827;
    --surface-2: #1e293b;
    --border: #263347;
    --text: #f1f5f9;
    --muted: #94a3b8;
    --accent: #60a5fa;
    --accent-soft: rgba(96, 165, 250, 0.16);
    --green: #34d399;
    --green-soft: rgba(52, 211, 153, 0.16);
    --red: #f87171;
    --red-soft: rgba(248, 113, 113, 0.16);
    --amber: #fbbf24;
    --amber-soft: rgba(251, 191, 36, 0.16);
    --grid: #1e293b;
    --shadow: 0 2px 8px rgba(0, 0, 0, 0.35);
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    font-family: var(--sans);
    background: var(--bg);
    color: var(--text);
    line-height: 1.5;
    -webkit-font-smoothing: antialiased;
  }}
  .container {{
    max-width: 1280px;
    margin: 0 auto;
    padding: 24px 20px 56px;
  }}
  .topbar {{
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: flex-start;
    gap: 16px;
    margin-bottom: 22px;
  }}
  .brand-row {{
    display: flex;
    align-items: center;
    gap: 10px;
    flex-wrap: wrap;
  }}
  .brand-badge {{
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 3px 10px;
    border-radius: 999px;
    font-size: 12px;
    font-weight: 600;
    background: var(--accent-soft);
    color: var(--accent);
  }}
  .privacy-badge {{
    display: inline-flex;
    align-items: center;
    gap: 5px;
    padding: 3px 10px;
    border-radius: 999px;
    font-size: 12px;
    font-weight: 500;
    background: var(--green-soft);
    color: var(--green);
  }}
  h1 {{
    margin: 6px 0 4px;
    font-size: 26px;
    font-weight: 750;
    letter-spacing: -0.02em;
  }}
  .meta-line {{
    font-size: 13px;
    color: var(--muted);
    display: flex;
    flex-wrap: wrap;
    gap: 12px;
  }}
  .actions {{
    display: flex;
    gap: 8px;
    flex-wrap: wrap;
  }}
  button.btn {{
    appearance: none;
    border: 1px solid var(--border);
    background: var(--surface);
    color: var(--text);
    padding: 8px 13px;
    border-radius: 8px;
    font-size: 13px;
    font-weight: 600;
    cursor: pointer;
    box-shadow: var(--shadow);
    transition: border-color 0.15s, background 0.15s;
  }}
  button.btn:hover {{
    border-color: var(--accent);
    background: var(--surface-2);
  }}
  .banner {{
    padding: 10px 14px;
    border-radius: 10px;
    font-size: 13px;
    margin-bottom: 18px;
    background: var(--amber-soft);
    color: var(--amber);
    border: 1px solid rgba(217, 119, 6, 0.25);
  }}
  .kpi-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(195px, 1fr));
    gap: 14px;
    margin-bottom: 20px;
  }}
  .kpi-card {{
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    padding: 16px 18px;
    box-shadow: var(--shadow);
  }}
  .kpi-label {{
    font-size: 12px;
    font-weight: 600;
    color: var(--muted);
    text-transform: uppercase;
    letter-spacing: 0.04em;
    margin-bottom: 6px;
  }}
  .kpi-value {{
    font-family: var(--mono);
    font-size: 22px;
    font-weight: 700;
    letter-spacing: -0.02em;
  }}
  .kpi-sub {{
    margin-top: 4px;
    font-size: 12px;
    color: var(--muted);
    font-family: var(--mono);
  }}
  .pos {{ color: var(--green); }}
  .neg {{ color: var(--red); }}
  .neu {{ color: var(--text); }}

  .grid-2 {{
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 16px;
    margin-bottom: 16px;
  }}
  @media (max-width: 900px) {{
    .grid-2 {{ grid-template-columns: 1fr; }}
  }}
  .card {{
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    padding: 18px 20px;
    box-shadow: var(--shadow);
    margin-bottom: 16px;
  }}
  .grid-2 > .card {{ margin-bottom: 0; }}
  .card-head {{
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    gap: 12px;
    margin-bottom: 12px;
    flex-wrap: wrap;
  }}
  .card-title {{
    margin: 0;
    font-size: 15px;
    font-weight: 700;
  }}
  .card-sub {{
    margin: 2px 0 0;
    font-size: 12px;
    color: var(--muted);
  }}
  .legend {{
    display: flex;
    gap: 12px;
    font-size: 12px;
    color: var(--muted);
    align-items: center;
  }}
  .legend-dot {{
    display: inline-block;
    width: 10px;
    height: 10px;
    border-radius: 3px;
    margin-right: 4px;
    vertical-align: middle;
  }}
  .chart-wrap {{
    position: relative;
    width: 100%;
    overflow: hidden;
  }}
  .chart-wrap svg {{
    width: 100%;
    height: auto;
    display: block;
  }}
  .tooltip {{
    position: fixed;
    pointer-events: none;
    z-index: 9999;
    background: #0f172a;
    color: #f8fafc;
    border: 1px solid #334155;
    border-radius: 8px;
    padding: 8px 11px;
    font-size: 12px;
    font-family: var(--mono);
    box-shadow: 0 8px 24px rgba(0, 0, 0, 0.25);
    opacity: 0;
    transition: opacity 0.1s;
    max-width: 280px;
    line-height: 1.45;
  }}
  .heatmap-table {{
    width: 100%;
    border-collapse: separate;
    border-spacing: 4px;
    font-size: 12px;
    font-family: var(--mono);
  }}
  .heatmap-table th {{
    color: var(--muted);
    font-weight: 600;
    padding: 4px;
    text-align: center;
  }}
  .heatmap-cell {{
    border-radius: 6px;
    padding: 7px 4px;
    text-align: center;
    font-weight: 600;
    border: 1px solid transparent;
    transition: transform 0.1s;
  }}
  .heatmap-cell:hover {{
    transform: scale(1.04);
    border-color: var(--text);
  }}
  .stat-list {{
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 10px 18px;
    font-size: 13px;
  }}
  @media (max-width: 600px) {{
    .stat-list {{ grid-template-columns: 1fr; }}
  }}
  .stat-row {{
    display: flex;
    justify-content: space-between;
    padding: 7px 0;
    border-bottom: 1px dashed var(--border);
    gap: 8px;
  }}
  .stat-k {{ color: var(--muted); }}
  .stat-v {{ font-family: var(--mono); font-weight: 600; text-align: right; }}

  .drag-bar {{
    height: 14px;
    border-radius: 999px;
    overflow: hidden;
    display: flex;
    background: var(--surface-2);
    margin: 12px 0 8px;
  }}
  .toolbar {{
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 12px;
  }}
  .search-input {{
    border: 1px solid var(--border);
    background: var(--bg);
    color: var(--text);
    padding: 7px 12px;
    border-radius: 8px;
    font-size: 13px;
    min-width: 220px;
    outline: none;
  }}
  .search-input:focus {{ border-color: var(--accent); }}
  .pills {{
    display: flex;
    gap: 6px;
    flex-wrap: wrap;
  }}
  .pill {{
    border: 1px solid var(--border);
    background: var(--bg);
    color: var(--muted);
    padding: 5px 11px;
    border-radius: 999px;
    font-size: 12px;
    font-weight: 600;
    cursor: pointer;
  }}
  .pill.active {{
    background: var(--accent);
    color: #ffffff;
    border-color: var(--accent);
  }}
  .table-wrap {{
    overflow-x: auto;
    border: 1px solid var(--border);
    border-radius: 10px;
  }}
  table.data-table {{
    width: 100%;
    border-collapse: collapse;
    font-size: 13px;
  }}
  table.data-table th, table.data-table td {{
    padding: 9px 11px;
    border-bottom: 1px solid var(--border);
    white-space: nowrap;
    text-align: right;
  }}
  table.data-table th:first-child, table.data-table td:first-child,
  table.data-table th.left, table.data-table td.left {{
    text-align: left;
  }}
  table.data-table th {{
    background: var(--surface-2);
    color: var(--muted);
    font-size: 11.5px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.03em;
    user-select: none;
  }}
  table.data-table th.sortable {{ cursor: pointer; }}
  table.data-table th.sortable:hover {{ color: var(--accent); }}
  table.data-table td.mono {{ font-family: var(--mono); }}
  table.data-table tbody tr:hover {{ background: var(--surface-2); }}
  .tag {{
    display: inline-block;
    padding: 2px 7px;
    border-radius: 5px;
    font-size: 11px;
    font-weight: 700;
    font-family: var(--mono);
  }}
  .tag-long {{ background: var(--green-soft); color: var(--green); }}
  .tag-short {{ background: var(--red-soft); color: var(--red); }}
  .tag-dt {{ background: var(--amber-soft); color: var(--amber); margin-left: 4px; }}
  .footer {{
    margin-top: 28px;
    text-align: center;
    font-size: 12px;
    color: var(--muted);
  }}
  .empty {{
    text-align: center;
    color: var(--muted);
    padding: 28px 12px;
    font-size: 14px;
  }}
  @media print {{
    body {{ background: #ffffff; }}
    .actions, .toolbar {{ display: none !important; }}
    .card, .kpi-card {{ box-shadow: none; break-inside: avoid; }}
  }}
</style>
</head>
<body>
<div class="container">
  <div class="topbar">
    <div>
      <div class="brand-row">
        <span class="brand-badge">fillsheet v0.1.0</span>
        <span class="privacy-badge" id="privacyBadge"></span>
      </div>
      <h1 id="reportTitle"></h1>
      <div class="meta-line" id="metaLine"></div>
    </div>
    <div class="actions">
      <button class="btn" id="themeBtn" type="button"></button>
      <button class="btn" id="printBtn" type="button"></button>
    </div>
  </div>

  <div id="banners"></div>
  <div class="kpi-grid" id="kpiGrid"></div>

  <div class="card">
    <div class="card-head">
      <div>
        <h2 class="card-title" id="equityTitle"></h2>
        <p class="card-sub" id="equitySub"></p>
      </div>
      <div class="legend">
        <span><i class="legend-dot" style="background:var(--accent)"></i>Net</span>
        <span><i class="legend-dot" style="background:var(--muted)"></i>Gross (Pre-Cost)</span>
      </div>
    </div>
    <div class="chart-wrap" id="equityChart"></div>
  </div>

  <div class="grid-2">
    <div class="card">
      <div class="card-head">
        <div>
          <h2 class="card-title" id="ddTitle"></h2>
          <p class="card-sub" id="ddSub"></p>
        </div>
      </div>
      <div class="chart-wrap" id="ddChart"></div>
    </div>
    <div class="card">
      <div class="card-head">
        <div>
          <h2 class="card-title" id="costTitle"></h2>
        </div>
      </div>
      <div id="costAudit"></div>
    </div>
  </div>

  <div class="card">
    <div class="card-head">
      <div>
        <h2 class="card-title" id="monthlyTitle"></h2>
        <p class="card-sub" id="monthlySub"></p>
      </div>
    </div>
    <div id="monthlyHeatmap"></div>
  </div>

  <div class="grid-2">
    <div class="card">
      <div class="card-head">
        <div>
          <h2 class="card-title" id="symbolTitle"></h2>
          <p class="card-sub" id="symbolSub"></p>
        </div>
      </div>
      <div class="chart-wrap" id="symbolChart"></div>
    </div>
    <div class="card">
      <div class="card-head">
        <div>
          <h2 class="card-title" id="scatterTitle"></h2>
          <p class="card-sub" id="scatterSub"></p>
        </div>
      </div>
      <div class="chart-wrap" id="scatterChart"></div>
    </div>
  </div>

  <div class="grid-2">
    <div class="card">
      <div class="card-head">
        <div>
          <h2 class="card-title" id="weekdayTitle"></h2>
          <p class="card-sub" id="weekdaySub"></p>
        </div>
      </div>
      <div class="chart-wrap" id="weekdayChart"></div>
    </div>
    <div class="card">
      <div class="card-head">
        <div><h2 class="card-title" id="symbolTableTitle">Symbol Breakdown</h2></div>
      </div>
      <div class="table-wrap" id="symbolTableWrap"></div>
    </div>
  </div>

  <div class="card" id="openSection" style="display:none">
    <div class="card-head">
      <div><h2 class="card-title" id="openTitle"></h2></div>
    </div>
    <div class="table-wrap" id="openTableWrap"></div>
  </div>

  <div class="card">
    <div class="card-head">
      <div><h2 class="card-title" id="tradesTitle"></h2></div>
    </div>
    <div class="toolbar">
      <input class="search-input" id="tradeSearch" type="search" />
      <div class="pills" id="filterPills"></div>
    </div>
    <div class="table-wrap" id="tradesTableWrap"></div>
  </div>

  <div class="footer">
    Generated locally by <strong>fillsheet</strong> (MIT License) · No external libraries, no telemetry, 100% offline.
  </div>
</div>

<div class="tooltip" id="tooltip"></div>

<script>
const PAYLOAD = {data_json};
const DATA = PAYLOAD.result;
const L = PAYLOAD.labels;
const M = DATA.metrics;
const CCY = DATA.currency || "USD";

const CCY_PREFIX = {{ TWD: "NT$", USD: "$", EUR: "€", GBP: "£", JPY: "¥", HKD: "HK$" }}[CCY] || (CCY + " ");
const CCY_DEC = (CCY === "TWD" || CCY === "JPY") ? 0 : 2;

function fmtMoney(v, signed = false) {{
  if (v === null || v === undefined || Number.isNaN(v)) return "N/A";
  const sign = v < 0 ? "-" : (signed && v > 0 ? "+" : "");
  return sign + CCY_PREFIX + Math.abs(v).toLocaleString("en-US", {{
    minimumFractionDigits: CCY_DEC,
    maximumFractionDigits: CCY_DEC,
  }});
}}
function fmtPct(v, signed = false) {{
  if (v === null || v === undefined || Number.isNaN(v)) return "N/A";
  const sign = (signed && v > 0) ? "+" : "";
  return sign + v.toFixed(2) + "%";
}}
function fmtRatio(v) {{
  return (v === null || v === undefined) ? "N/A" : v.toFixed(2);
}}
function esc(s) {{
  return String(s ?? "").replace(/[&<>"']/g, c => ({{ "&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;" }}[c]));
}}
function clsSign(v) {{
  if (v > 0) return "pos";
  if (v < 0) return "neg";
  return "neu";
}}

// Tooltip helpers
const tip = document.getElementById("tooltip");
function showTip(evt, htmlContent) {{
  tip.innerHTML = htmlContent;
  tip.style.opacity = "1";
  const x = Math.min(window.innerWidth - 295, evt.clientX + 14);
  const y = Math.min(window.innerHeight - 130, evt.clientY + 14);
  tip.style.left = Math.max(8, x) + "px";
  tip.style.top = Math.max(8, y) + "px";
}}
function hideTip() {{ tip.style.opacity = "0"; }}

// Header & controls
document.getElementById("privacyBadge").textContent = L.privacy;
document.getElementById("reportTitle").textContent = DATA.title;
document.getElementById("themeBtn").textContent = L.theme_btn;
document.getElementById("printBtn").textContent = L.print_btn;
document.getElementById("equityTitle").textContent = L.equity_title;
document.getElementById("equitySub").textContent = L.equity_sub;
document.getElementById("ddTitle").textContent = L.dd_title;
document.getElementById("ddSub").textContent = L.dd_sub;
document.getElementById("monthlyTitle").textContent = L.monthly_title;
document.getElementById("monthlySub").textContent = L.monthly_sub;
document.getElementById("symbolTitle").textContent = L.symbol_title;
document.getElementById("symbolSub").textContent = L.symbol_sub;
document.getElementById("scatterTitle").textContent = L.scatter_title;
document.getElementById("scatterSub").textContent = L.scatter_sub;
document.getElementById("weekdayTitle").textContent = L.weekday_title;
document.getElementById("weekdaySub").textContent = L.weekday_sub;
document.getElementById("costTitle").textContent = L.cost_title;
document.getElementById("tradesTitle").textContent = L.trades_title;
document.getElementById("openTitle").textContent = L.open_title;
document.getElementById("tradeSearch").placeholder = L.search_ph;

const periodStr = (M.start_date && M.end_date) ? `${{M.start_date}} → ${{M.end_date}} (${{M.span_days}}d)` : "N/A";
document.getElementById("metaLine").innerHTML = [
  `<span>Market: <strong>${{esc(DATA.market.toUpperCase())}}</strong></span>`,
  `<span>Matching: <strong>${{esc(DATA.matching_method.toUpperCase())}}</strong></span>`,
  `<span>Period: <strong>${{esc(periodStr)}}</strong></span>`,
  `<span>Fills: <strong>${{M.total_fills}}</strong> · Closed: <strong>${{M.closed_trades}}</strong> · Open: <strong>${{M.open_positions_count}}</strong></span>`,
].join("");

document.getElementById("themeBtn").addEventListener("click", () => {{
  const cur = document.documentElement.getAttribute("data-theme");
  document.documentElement.setAttribute("data-theme", cur === "dark" ? "light" : "dark");
}});
document.getElementById("printBtn").addEventListener("click", () => window.print());

// Banners
const banners = [];
if (M.initial_capital === null && M.closed_trades > 0) banners.push(L.capital_hint);
for (const w of (DATA.warnings || [])) banners.push(w);
document.getElementById("banners").innerHTML = banners.map(b => `<div class="banner">${{esc(b)}}</div>`).join("");

// KPI Cards
const kpis = [
  {{
    label: L.net_pnl,
    value: fmtMoney(M.net_pnl, true),
    cls: clsSign(M.net_pnl),
    sub: M.total_return_pct !== null
      ? `Return ${{fmtPct(M.total_return_pct, true)}} · CAGR ${{fmtPct(M.cagr_pct, true)}}`
      : `Gross ${{fmtMoney(M.gross_pnl, true)}}`,
  }},
  {{
    label: L.win_rate,
    value: fmtPct(M.win_rate),
    cls: M.win_rate >= 50 ? "pos" : "neg",
    sub: `${{M.winning_trades}}W / ${{M.losing_trades}}L / ${{M.breakeven_trades}}BE · PF ${{fmtRatio(M.profit_factor)}}`,
  }},
  {{
    label: L.max_dd,
    value: fmtMoney(M.max_drawdown),
    cls: M.max_drawdown < 0 ? "neg" : "neu",
    sub: `${{M.max_drawdown_pct !== null ? fmtPct(M.max_drawdown_pct) + " · " : ""}}${{M.max_drawdown_duration_days.toFixed(1)}}d max underwater`,
  }},
  {{
    label: L.cost_drag,
    value: fmtMoney(M.total_costs),
    cls: "neu",
    sub: M.cost_drag_pct !== null
      ? `${{fmtPct(M.cost_drag_pct)}} of gross · Fee ${{fmtMoney(M.total_fees)}} / Tax ${{fmtMoney(M.total_tax)}}`
      : `Fee ${{fmtMoney(M.total_fees)}} · Tax ${{fmtMoney(M.total_tax)}}`,
  }},
  {{
    label: L.expectancy,
    value: fmtMoney(M.expectancy, true),
    cls: clsSign(M.expectancy),
    sub: `${{fmtPct(M.expectancy_pct, true)}} / trade · Payoff ${{fmtRatio(M.payoff_ratio)}}`,
  }},
  {{
    label: L.risk_ratios,
    value: `${{fmtRatio(M.sharpe_ratio)}} / ${{fmtRatio(M.sortino_ratio)}}`,
    cls: (M.sharpe_ratio !== null && M.sharpe_ratio >= 1) ? "pos" : "neu",
    sub: `Calmar ${{fmtRatio(M.calmar_ratio)}} · Streak ${{M.max_consecutive_wins}}W / ${{M.max_consecutive_losses}}L`,
  }},
];
document.getElementById("kpiGrid").innerHTML = kpis.map(k => `
  <div class="kpi-card">
    <div class="kpi-label">${{esc(k.label)}}</div>
    <div class="kpi-value ${{k.cls}}">${{esc(k.value)}}</div>
    <div class="kpi-sub">${{esc(k.sub)}}</div>
  </div>
`).join("");

// Cost audit & holding stats
(() => {{
  const grossAbs = Math.max(Math.abs(M.gross_pnl), M.total_costs, 1);
  const feePct = Math.min(100, (M.total_fees / grossAbs) * 100);
  const taxPct = Math.min(100 - feePct, (M.total_tax / grossAbs) * 100);
  const netPct = Math.max(0, 100 - feePct - taxPct);
  const barHtml = M.gross_pnl > 0 ? `
    <div class="drag-bar" title="Net vs Fees vs Tax">
      <div style="width:${{netPct.toFixed(1)}}%;background:var(--green)"></div>
      <div style="width:${{feePct.toFixed(1)}}%;background:var(--amber)"></div>
      <div style="width:${{taxPct.toFixed(1)}}%;background:var(--red)"></div>
    </div>
    <div style="display:flex;gap:14px;font-size:11.5px;color:var(--muted);margin-bottom:12px;flex-wrap:wrap;">
      <span><i class="legend-dot" style="background:var(--green)"></i>Net ${{fmtMoney(M.net_pnl)}}</span>
      <span><i class="legend-dot" style="background:var(--amber)"></i>Fees ${{fmtMoney(M.total_fees)}}</span>
      <span><i class="legend-dot" style="background:var(--red)"></i>Tax ${{fmtMoney(M.total_tax)}}</span>
    </div>` : "";
  const rows = [
    ["Initial Capital", M.initial_capital ? fmtMoney(M.initial_capital) : "Not set"],
    ["Ending Equity", M.ending_equity ? fmtMoney(M.ending_equity) : "Not set"],
    ["Average Win", fmtMoney(M.avg_win, true)],
    ["Average Loss", fmtMoney(M.avg_loss, true)],
    ["Largest Win", fmtMoney(M.largest_win, true)],
    ["Largest Loss", fmtMoney(M.largest_loss, true)],
    ["Avg Hold (Win / Loss)", `${{M.avg_win_holding_days.toFixed(1)}}d / ${{M.avg_loss_holding_days.toFixed(1)}}d`],
    ["Day Trades", String(M.day_trades_count)],
    ["Top Symbol Share", M.top_symbol ? `${{M.top_symbol}} (${{fmtPct(M.top_symbol_pnl_share_pct, true)}})` : "N/A"],
    ["Total Costs", fmtMoney(M.total_costs)],
  ];
  document.getElementById("costAudit").innerHTML = barHtml + `<div class="stat-list">` +
    rows.map(([k, v]) => `<div class="stat-row"><span class="stat-k">${{esc(k)}}</span><span class="stat-v">${{esc(v)}}</span></div>`).join("") +
    `</div>`;
}})();

// 1. Equity Curve SVG (Net vs Gross)
(() => {{
  const el = document.getElementById("equityChart");
  const pts = DATA.equity_curve || [];
  if (!pts.length) {{ el.innerHTML = `<div class="empty">${{esc(L.no_trades)}}</div>`; return; }}
  const W = 1140, H = 290, padL = 78, padR = 24, padT = 18, padB = 34;
  const base = M.initial_capital || 0;
  const series = [{{ date_str: M.start_date || pts[0].date_str, net: base, gross: base, symbol: "START", trade_net_pnl: 0, drawdown: 0 }}]
    .concat(pts.map(p => ({{
      date_str: p.date_str,
      net: p.equity,
      gross: base + p.cumulative_gross_pnl,
      symbol: p.symbol,
      trade_net_pnl: p.trade_net_pnl,
      drawdown: p.drawdown,
    }})));
  const vals = series.flatMap(s => [s.net, s.gross]);
  let minY = Math.min(...vals), maxY = Math.max(...vals);
  if (minY === maxY) {{ minY -= 1; maxY += 1; }}
  const yPad = (maxY - minY) * 0.08;
  minY -= yPad; maxY += yPad;

  const xOf = i => padL + (i / Math.max(1, series.length - 1)) * (W - padL - padR);
  const yOf = v => padT + (1 - (v - minY) / (maxY - minY)) * (H - padT - padB);

  const netPath = series.map((s, i) => `${{i === 0 ? "M" : "L"}}${{xOf(i).toFixed(1)}},${{yOf(s.net).toFixed(1)}}`).join(" ");
  const grossPath = series.map((s, i) => `${{i === 0 ? "M" : "L"}}${{xOf(i).toFixed(1)}},${{yOf(s.gross).toFixed(1)}}`).join(" ");
  const areaPath = `${{netPath}} L${{xOf(series.length - 1).toFixed(1)}},${{(H - padB).toFixed(1)}} L${{xOf(0).toFixed(1)}},${{(H - padB).toFixed(1)}} Z`;

  let grid = "";
  for (let k = 0; k <= 4; k++) {{
    const val = minY + (k / 4) * (maxY - minY);
    const y = yOf(val);
    grid += `<line x1="${{padL}}" y1="${{y}}" x2="${{W - padR}}" y2="${{y}}" stroke="var(--grid)" stroke-width="1" />`;
    grid += `<text x="${{padL - 8}}" y="${{y + 4}}" text-anchor="end" fill="var(--muted)" font-size="11" font-family="var(--mono)">${{esc(fmtMoney(val))}}</text>`;
  }}
  const baseY = yOf(base);
  grid += `<line x1="${{padL}}" y1="${{baseY}}" x2="${{W - padR}}" y2="${{baseY}}" stroke="var(--muted)" stroke-dasharray="3 4" stroke-opacity="0.5" />`;

  const stepX = Math.max(1, Math.floor(series.length / 6));
  let xLabels = "";
  for (let i = 0; i < series.length; i += stepX) {{
    xLabels += `<text x="${{xOf(i)}}" y="${{H - 10}}" text-anchor="middle" fill="var(--muted)" font-size="11" font-family="var(--mono)">${{esc(series[i].date_str)}}</text>`;
  }}
  const circles = series.map((s, i) => `
    <circle cx="${{xOf(i).toFixed(1)}}" cy="${{yOf(s.net).toFixed(1)}}" r="${{series.length > 80 ? 3 : 4.2}}"
      fill="var(--accent)" fill-opacity="${{i === 0 ? 0.4 : 0.9}}" stroke="var(--surface)" stroke-width="1.5"
      data-idx="${{i}}" style="cursor:pointer" />
  `).join("");

  el.innerHTML = `<svg viewBox="0 0 ${{W}} ${{H}}">
    <defs>
      <linearGradient id="eqGrad" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" stop-color="var(--accent)" stop-opacity="0.22"/>
        <stop offset="100%" stop-color="var(--accent)" stop-opacity="0.01"/>
      </linearGradient>
    </defs>
    ${{grid}}
    <path d="${{areaPath}}" fill="url(#eqGrad)" />
    <path d="${{grossPath}}" fill="none" stroke="var(--muted)" stroke-width="1.8" stroke-dasharray="5 4" />
    <path d="${{netPath}}" fill="none" stroke="var(--accent)" stroke-width="2.6" />
    ${{circles}}
    ${{xLabels}}
  </svg>`;

  el.querySelectorAll("circle").forEach(c => {{
    c.addEventListener("mousemove", evt => {{
      const s = series[Number(c.dataset.idx)];
      showTip(evt, `
        <div><strong>${{esc(s.date_str)}}</strong> · ${{esc(s.symbol)}}</div>
        <div>Net Equity: ${{esc(fmtMoney(s.net))}}</div>
        <div>Gross Equity: ${{esc(fmtMoney(s.gross))}}</div>
        <div>Trade Net: ${{esc(fmtMoney(s.trade_net_pnl, true))}}</div>
        <div>Drawdown: ${{esc(fmtMoney(s.drawdown))}}</div>
      `);
    }});
    c.addEventListener("mouseleave", hideTip);
  }});
}})();

// 2. Underwater Drawdown SVG
(() => {{
  const el = document.getElementById("ddChart");
  const pts = DATA.equity_curve || [];
  if (!pts.length) {{ el.innerHTML = `<div class="empty">${{esc(L.no_trades)}}</div>`; return; }}
  const usePct = M.initial_capital !== null;
  const W = 560, H = 225, padL = 68, padR = 16, padT = 16, padB = 30;
  const vals = pts.map(p => usePct ? p.drawdown_pct : p.drawdown);
  const minY = Math.min(-0.01, ...vals) * 1.12;
  const xOf = i => padL + (i / Math.max(1, pts.length - 1)) * (W - padL - padR);
  const yOf = v => padT + ((0 - v) / (0 - minY)) * (H - padT - padB);

  const line = pts.map((p, i) => `${{i === 0 ? "M" : "L"}}${{xOf(i).toFixed(1)}},${{yOf(vals[i]).toFixed(1)}}`).join(" ");
  const area = `M${{xOf(0).toFixed(1)}},${{yOf(0).toFixed(1)}} ${{pts.map((p, i) => `L${{xOf(i).toFixed(1)}},${{yOf(vals[i]).toFixed(1)}}`).join(" ")}} L${{xOf(pts.length - 1).toFixed(1)}},${{yOf(0).toFixed(1)}} Z`;

  let grid = "";
  for (let k = 0; k <= 3; k++) {{
    const val = (k / 3) * minY;
    const y = yOf(val);
    grid += `<line x1="${{padL}}" y1="${{y}}" x2="${{W - padR}}" y2="${{y}}" stroke="var(--grid)" />`;
    grid += `<text x="${{padL - 8}}" y="${{y + 4}}" text-anchor="end" fill="var(--muted)" font-size="10.5" font-family="var(--mono)">${{esc(usePct ? fmtPct(val) : fmtMoney(val))}}</text>`;
  }}
  const dots = pts.map((p, i) => `<circle cx="${{xOf(i).toFixed(1)}}" cy="${{yOf(vals[i]).toFixed(1)}}" r="3.5" fill="var(--red)" fill-opacity="0.85" data-idx="${{i}}" style="cursor:pointer" />`).join("");
  el.innerHTML = `<svg viewBox="0 0 ${{W}} ${{H}}">
    ${{grid}}
    <path d="${{area}}" fill="var(--red-soft)" />
    <path d="${{line}}" fill="none" stroke="var(--red)" stroke-width="2" />
    ${{dots}}
  </svg>`;
  el.querySelectorAll("circle").forEach(c => {{
    c.addEventListener("mousemove", evt => {{
      const p = pts[Number(c.dataset.idx)];
      showTip(evt, `
        <div><strong>${{esc(p.date_str)}}</strong> · ${{esc(p.symbol)}}</div>
        <div>Drawdown: ${{esc(fmtMoney(p.drawdown))}}</div>
        ${{usePct ? `<div>Drawdown %: ${{esc(fmtPct(p.drawdown_pct))}}</div>` : ""}}
      `);
    }});
    c.addEventListener("mouseleave", hideTip);
  }});
}})();

// 3. Monthly Performance Heatmap
(() => {{
  const el = document.getElementById("monthlyHeatmap");
  const months = DATA.by_month || [];
  if (!months.length) {{ el.innerHTML = `<div class="empty">${{esc(L.no_trades)}}</div>`; return; }}
  const byYear = {{}};
  let maxAbs = 1;
  for (const m of months) {{
    maxAbs = Math.max(maxAbs, Math.abs(m.net_pnl));
    byYear[m.year] = byYear[m.year] || {{}};
    byYear[m.year][m.month] = m;
  }}
  const mNames = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"];
  const years = Object.keys(byYear).sort();
  let htmlStr = `<table class="heatmap-table"><thead><tr><th>Year</th>${{mNames.map(n => `<th>${{n}}</th>`).join("")}}<th>YTD</th></tr></thead><tbody>`;
  for (const yr of years) {{
    let ytd = 0;
    htmlStr += `<tr><th>${{yr}}</th>`;
    for (let mo = 1; mo <= 12; mo++) {{
      const cell = byYear[yr][mo];
      if (!cell) {{
        htmlStr += `<td class="heatmap-cell" style="background:var(--surface-2);color:var(--muted);opacity:0.45">—</td>`;
      }} else {{
        ytd += cell.net_pnl;
        const intensity = Math.min(0.85, 0.16 + 0.68 * (Math.abs(cell.net_pnl) / maxAbs));
        const bg = cell.net_pnl >= 0 ? `rgba(5, 150, 105, ${{intensity.toFixed(2)}})` : `rgba(220, 38, 38, ${{intensity.toFixed(2)}})`;
        const fg = intensity > 0.45 ? "#ffffff" : "var(--text)";
        const label = cell.return_pct !== null ? fmtPct(cell.return_pct, true) : fmtMoney(cell.net_pnl, true);
        htmlStr += `<td class="heatmap-cell" style="background:${{bg}};color:${{fg}}" data-tip="${{esc(`${{cell.label}}: ${{fmtMoney(cell.net_pnl, true)}} (${{cell.trade_count}} trades, ${{cell.wins}} wins)`)}}">${{esc(label)}}</td>`;
      }}
    }}
    const ytdCls = clsSign(ytd);
    htmlStr += `<td class="heatmap-cell ${{ytdCls}}" style="background:var(--surface-2)">${{esc(fmtMoney(ytd, true))}}</td></tr>`;
  }}
  htmlStr += `</tbody></table>`;
  el.innerHTML = htmlStr;
  el.querySelectorAll("[data-tip]").forEach(td => {{
    td.addEventListener("mousemove", evt => showTip(evt, esc(td.dataset.tip)));
    td.addEventListener("mouseleave", hideTip);
  }});
}})();

// 4. Symbol P&L Horizontal Bar Chart + Table
(() => {{
  const el = document.getElementById("symbolChart");
  const syms = DATA.by_symbol || [];
  if (!syms.length) {{
    el.innerHTML = `<div class="empty">${{esc(L.no_trades)}}</div>`;
    document.getElementById("symbolTableWrap").innerHTML = `<div class="empty">${{esc(L.no_trades)}}</div>`;
    return;
  }}
  const top = syms.slice(0, 12);
  const rowH = 28, padL = 74, padR = 88, padT = 10, padB = 12;
  const W = 560, H = padT + padB + top.length * rowH;
  const maxAbs = Math.max(1, ...top.map(s => Math.abs(s.net_pnl)));
  const zeroX = padL + (W - padL - padR) / 2;
  const halfW = (W - padL - padR) / 2;

  let bars = `<line x1="${{zeroX}}" y1="${{padT}}" x2="${{zeroX}}" y2="${{H - padB}}" stroke="var(--grid)" stroke-width="1.5" />`;
  top.forEach((s, i) => {{
    const y = padT + i * rowH + 4;
    const bw = (Math.abs(s.net_pnl) / maxAbs) * (halfW - 6);
    const x = s.net_pnl >= 0 ? zeroX : zeroX - bw;
    const fill = s.net_pnl >= 0 ? "var(--green)" : "var(--red)";
    bars += `<text x="${{padL - 8}}" y="${{y + 14}}" text-anchor="end" fill="var(--text)" font-size="11.5" font-weight="700" font-family="var(--mono)">${{esc(s.symbol)}}</text>`;
    bars += `<rect x="${{x.toFixed(1)}}" y="${{y}}" width="${{Math.max(2, bw).toFixed(1)}}" height="18" rx="4" fill="${{fill}}" fill-opacity="0.88" data-idx="${{i}}" style="cursor:pointer" />`;
    bars += `<text x="${{W - 6}}" y="${{y + 14}}" text-anchor="end" fill="${{fill}}" font-size="11" font-family="var(--mono)">${{esc(fmtMoney(s.net_pnl, true))}}</text>`;
  }});
  el.innerHTML = `<svg viewBox="0 0 ${{W}} ${{H}}">${{bars}}</svg>`;
  el.querySelectorAll("rect").forEach(r => {{
    r.addEventListener("mousemove", evt => {{
      const s = top[Number(r.dataset.idx)];
      showTip(evt, `
        <div><strong>${{esc(s.symbol)}}</strong> (${{s.trade_count}} trades)</div>
        <div>Net P&L: ${{esc(fmtMoney(s.net_pnl, true))}}</div>
        <div>Win Rate: ${{s.win_rate.toFixed(1)}}% · PF: ${{esc(fmtRatio(s.profit_factor))}}</div>
        <div>Costs: ${{esc(fmtMoney(s.total_fees + s.total_tax))}}</div>
      `);
    }});
    r.addEventListener("mouseleave", hideTip);
  }});

  document.getElementById("symbolTableWrap").innerHTML = `
    <table class="data-table">
      <thead><tr>
        <th class="left">Symbol</th><th>Trades</th><th>Win %</th><th>Net P&L</th><th>Costs</th><th>Avg Hold</th>
      </tr></thead>
      <tbody>
        ${{syms.map(s => `
          <tr>
            <td class="left mono"><strong>${{esc(s.symbol)}}</strong></td>
            <td class="mono">${{s.trade_count}}</td>
            <td class="mono">${{s.win_rate.toFixed(1)}}%</td>
            <td class="mono ${{clsSign(s.net_pnl)}}"><strong>${{esc(fmtMoney(s.net_pnl, true))}}</strong></td>
            <td class="mono">${{esc(fmtMoney(s.total_fees + s.total_tax))}}</td>
            <td class="mono">${{s.avg_holding_days.toFixed(1)}}d</td>
          </tr>`).join("")}}
      </tbody>
    </table>`;
}})();

// 5. Holding Days vs Return % Scatter
(() => {{
  const el = document.getElementById("scatterChart");
  const trades = DATA.closed_trades || [];
  if (!trades.length) {{ el.innerHTML = `<div class="empty">${{esc(L.no_trades)}}</div>`; return; }}
  const W = 560, H = 260, padL = 58, padR = 20, padT = 16, padB = 34;
  const maxX = Math.max(1, ...trades.map(t => t.holding_days)) * 1.08;
  const rets = trades.map(t => t.return_pct);
  let minY = Math.min(-1, ...rets), maxY = Math.max(1, ...rets);
  const padY = (maxY - minY) * 0.12;
  minY -= padY; maxY += padY;
  const xOf = d => padL + (d / maxX) * (W - padL - padR);
  const yOf = r => padT + (1 - (r - minY) / (maxY - minY)) * (H - padT - padB);

  let grid = `<line x1="${{padL}}" y1="${{yOf(0)}}" x2="${{W - padR}}" y2="${{yOf(0)}}" stroke="var(--muted)" stroke-dasharray="4 4" stroke-opacity="0.65" />`;
  for (let k = 0; k <= 4; k++) {{
    const yv = minY + (k / 4) * (maxY - minY);
    grid += `<line x1="${{padL}}" y1="${{yOf(yv)}}" x2="${{W - padR}}" y2="${{yOf(yv)}}" stroke="var(--grid)" />`;
    grid += `<text x="${{padL - 8}}" y="${{yOf(yv) + 4}}" text-anchor="end" fill="var(--muted)" font-size="10.5" font-family="var(--mono)">${{yv.toFixed(1)}}%</text>`;
  }}
  for (let k = 0; k <= 4; k++) {{
    const xv = (k / 4) * maxX;
    grid += `<text x="${{xOf(xv)}}" y="${{H - 10}}" text-anchor="middle" fill="var(--muted)" font-size="10.5" font-family="var(--mono)">${{xv.toFixed(0)}}d</text>`;
  }}
  const pts = trades.map((t, i) => `
    <circle cx="${{xOf(t.holding_days).toFixed(1)}}" cy="${{yOf(t.return_pct).toFixed(1)}}" r="5"
      fill="${{t.net_pnl >= 0 ? "var(--green)" : "var(--red)"}}" fill-opacity="0.78" stroke="var(--surface)" stroke-width="1.2"
      data-idx="${{i}}" style="cursor:pointer" />
  `).join("");
  el.innerHTML = `<svg viewBox="0 0 ${{W}} ${{H}}">${{grid}}${{pts}}</svg>`;
  el.querySelectorAll("circle").forEach(c => {{
    c.addEventListener("mousemove", evt => {{
      const t = trades[Number(c.dataset.idx)];
      showTip(evt, `
        <div><strong>#${{t.trade_id}} ${{esc(t.symbol)}}</strong> (${{t.direction}})</div>
        <div>Return: ${{esc(fmtPct(t.return_pct, true))}} · Net: ${{esc(fmtMoney(t.net_pnl, true))}}</div>
        <div>Hold: ${{t.holding_days.toFixed(1)}}d (${{esc(t.entry_time.slice(0,10))}} → ${{esc(t.exit_time.slice(0,10))}})</div>
      `);
    }});
    c.addEventListener("mouseleave", hideTip);
  }});
}})();

// 6. Weekday Performance Bar Chart
(() => {{
  const el = document.getElementById("weekdayChart");
  const wds = DATA.by_weekday || [];
  if (!wds.length) {{ el.innerHTML = `<div class="empty">${{esc(L.no_trades)}}</div>`; return; }}
  const W = 560, H = 225, padL = 70, padR = 16, padT = 18, padB = 34;
  const maxAbs = Math.max(1, ...wds.map(w => Math.abs(w.net_pnl))) * 1.15;
  const zeroY = padT + (H - padT - padB) / 2;
  const halfH = (H - padT - padB) / 2;
  const slot = (W - padL - padR) / wds.length;

  let svg = `<line x1="${{padL}}" y1="${{zeroY}}" x2="${{W - padR}}" y2="${{zeroY}}" stroke="var(--grid)" stroke-width="1.5" />`;
  svg += `<text x="${{padL - 8}}" y="${{padT + 8}}" text-anchor="end" fill="var(--muted)" font-size="10.5" font-family="var(--mono)">${{esc(fmtMoney(maxAbs, true))}}</text>`;
  svg += `<text x="${{padL - 8}}" y="${{H - padB}}" text-anchor="end" fill="var(--muted)" font-size="10.5" font-family="var(--mono)">${{esc(fmtMoney(-maxAbs))}}</text>`;
  wds.forEach((w, i) => {{
    const cx = padL + i * slot + slot / 2;
    const bw = Math.min(44, slot * 0.56);
    const bh = (Math.abs(w.net_pnl) / maxAbs) * (halfH - 4);
    const y = w.net_pnl >= 0 ? zeroY - bh : zeroY;
    const fill = w.net_pnl >= 0 ? "var(--green)" : "var(--red)";
    svg += `<rect x="${{(cx - bw / 2).toFixed(1)}}" y="${{y.toFixed(1)}}" width="${{bw.toFixed(1)}}" height="${{Math.max(2, bh).toFixed(1)}}" rx="4" fill="${{fill}}" fill-opacity="0.85" data-idx="${{i}}" style="cursor:pointer" />`;
    svg += `<text x="${{cx}}" y="${{H - 10}}" text-anchor="middle" fill="var(--muted)" font-size="11.5" font-weight="600">${{esc(w.name)}}</text>`;
  }});
  el.innerHTML = `<svg viewBox="0 0 ${{W}} ${{H}}">${{svg}}</svg>`;
  el.querySelectorAll("rect").forEach(r => {{
    r.addEventListener("mousemove", evt => {{
      const w = wds[Number(r.dataset.idx)];
      showTip(evt, `
        <div><strong>${{esc(w.name)}}</strong> (${{w.trade_count}} trades)</div>
        <div>Net P&L: ${{esc(fmtMoney(w.net_pnl, true))}}</div>
        <div>Win Rate: ${{w.win_rate.toFixed(1)}}% · Avg: ${{esc(fmtMoney(w.avg_pnl, true))}}</div>
      `);
    }});
    r.addEventListener("mouseleave", hideTip);
  }});
}})();

// 7. Open Positions Table
(() => {{
  const open = DATA.open_positions || [];
  if (!open.length) return;
  document.getElementById("openSection").style.display = "block";
  document.getElementById("openTableWrap").innerHTML = `
    <table class="data-table">
      <thead><tr>
        <th class="left">Symbol</th><th class="left">Side</th><th>Quantity</th><th>Avg Entry</th><th>Cost Basis</th><th>Acc. Fees</th><th class="left">First Entry</th>
      </tr></thead>
      <tbody>
        ${{open.map(p => `
          <tr>
            <td class="left mono"><strong>${{esc(p.symbol)}}</strong></td>
            <td class="left"><span class="tag ${{p.direction === "LONG" ? "tag-long" : "tag-short"}}">${{p.direction}}</span></td>
            <td class="mono">${{p.quantity.toLocaleString("en-US")}}</td>
            <td class="mono">${{p.avg_entry_price.toLocaleString("en-US", {{ maximumFractionDigits: 4 }})}}</td>
            <td class="mono">${{esc(fmtMoney(p.cost_basis))}}</td>
            <td class="mono">${{esc(fmtMoney(p.accumulated_fees))}}</td>
            <td class="left mono">${{esc((p.first_entry_time || "").slice(0, 10))}}</td>
          </tr>`).join("")}}
      </tbody>
    </table>`;
}})();

// 8. Interactive Searchable & Sortable Closed Trades Table
(() => {{
  const trades = DATA.closed_trades || [];
  let filterMode = "all";
  let query = "";
  let sortKey = "exit_time";
  let sortAsc = false;

  const pillDefs = [
    ["all", L.all],
    ["winners", L.winners],
    ["losers", L.losers],
    ["longs", L.longs],
    ["shorts", L.shorts],
    ["daytrades", L.daytrades],
  ];
  const pillsEl = document.getElementById("filterPills");
  pillsEl.innerHTML = pillDefs.map(([id, text]) =>
    `<button type="button" class="pill ${{id === "all" ? "active" : ""}}" data-filter="${{id}}">${{esc(text)}}</button>`
  ).join("");
  pillsEl.querySelectorAll(".pill").forEach(btn => {{
    btn.addEventListener("click", () => {{
      filterMode = btn.dataset.filter;
      pillsEl.querySelectorAll(".pill").forEach(b => b.classList.toggle("active", b === btn));
      renderTable();
    }});
  }});
  document.getElementById("tradeSearch").addEventListener("input", evt => {{
    query = evt.target.value.trim().toLowerCase();
    renderTable();
  }});

  function renderTable() {{
    const wrap = document.getElementById("tradesTableWrap");
    if (!trades.length) {{
      wrap.innerHTML = `<div class="empty">${{esc(L.no_trades)}}</div>`;
      return;
    }}
    let list = trades.filter(t => {{
      if (filterMode === "winners" && !(t.net_pnl > 0)) return false;
      if (filterMode === "losers" && !(t.net_pnl < 0)) return false;
      if (filterMode === "longs" && t.direction !== "LONG") return false;
      if (filterMode === "shorts" && t.direction !== "SHORT") return false;
      if (filterMode === "daytrades" && !t.is_day_trade) return false;
      if (query && !t.symbol.toLowerCase().includes(query) && !(t.note || "").toLowerCase().includes(query)) return false;
      return true;
    }});
    list.sort((a, b) => {{
      const va = sortKey === "total_cost" ? (a.entry_fee + a.exit_fee + a.tax) : a[sortKey];
      const vb = sortKey === "total_cost" ? (b.entry_fee + b.exit_fee + b.tax) : b[sortKey];
      if (typeof va === "string") return sortAsc ? va.localeCompare(vb) : vb.localeCompare(va);
      return sortAsc ? (va - vb) : (vb - va);
    }});

    const arrow = k => sortKey === k ? (sortAsc ? " ▲" : " ▼") : "";
    wrap.innerHTML = `
      <table class="data-table">
        <thead><tr>
          <th class="left sortable" data-k="trade_id">#${{arrow("trade_id")}}</th>
          <th class="left sortable" data-k="symbol">Symbol${{arrow("symbol")}}</th>
          <th class="left">Dir</th>
          <th class="left sortable" data-k="entry_time">Entry${{arrow("entry_time")}}</th>
          <th class="left sortable" data-k="exit_time">Exit${{arrow("exit_time")}}</th>
          <th>Qty</th>
          <th>Entry → Exit</th>
          <th class="sortable" data-k="holding_days">Hold${{arrow("holding_days")}}</th>
          <th class="sortable" data-k="total_cost">Fees+Tax${{arrow("total_cost")}}</th>
          <th class="sortable" data-k="net_pnl">Net P&L${{arrow("net_pnl")}}</th>
          <th class="sortable" data-k="return_pct">Return${{arrow("return_pct")}}</th>
          <th class="left">Note</th>
        </tr></thead>
        <tbody>
          ${{list.map(t => {{
            const cost = t.entry_fee + t.exit_fee + t.tax;
            return `<tr>
              <td class="left mono">${{t.trade_id}}</td>
              <td class="left mono"><strong>${{esc(t.symbol)}}</strong></td>
              <td class="left">
                <span class="tag ${{t.direction === "LONG" ? "tag-long" : "tag-short"}}">${{t.direction}}</span>
                ${{t.is_day_trade ? `<span class="tag tag-dt">DT</span>` : ""}}
              </td>
              <td class="left mono">${{esc((t.entry_time || "").slice(0, 10))}}</td>
              <td class="left mono">${{esc((t.exit_time || "").slice(0, 10))}}</td>
              <td class="mono">${{t.quantity.toLocaleString("en-US")}}</td>
              <td class="mono">${{t.entry_price.toLocaleString("en-US", {{maximumFractionDigits:4}})}} → ${{t.exit_price.toLocaleString("en-US", {{maximumFractionDigits:4}})}}</td>
              <td class="mono">${{t.holding_days.toFixed(1)}}d</td>
              <td class="mono">${{esc(fmtMoney(cost))}}</td>
              <td class="mono ${{clsSign(t.net_pnl)}}"><strong>${{esc(fmtMoney(t.net_pnl, true))}}</strong></td>
              <td class="mono ${{clsSign(t.return_pct)}}">${{esc(fmtPct(t.return_pct, true))}}</td>
              <td class="left" style="color:var(--muted);max-width:200px;overflow:hidden;text-overflow:ellipsis">${{esc(t.note)}}</td>
            </tr>`;
          }}).join("")}}
        </tbody>
      </table>`;
    wrap.querySelectorAll("th.sortable").forEach(th => {{
      th.addEventListener("click", () => {{
        const k = th.dataset.k;
        if (sortKey === k) sortAsc = !sortAsc;
        else {{ sortKey = k; sortAsc = (k === "symbol"); }}
        renderTable();
      }});
    }});
  }}
  renderTable();
}})();
</script>
</body>
</html>
"""
