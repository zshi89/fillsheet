# fillsheet

[English README](README.md)

**零外部套件相依、100% 本機離線的交易紀錄健檢與互動式報表產生器。**  
把券商對帳單或你的回測成交紀錄 CSV，一秒轉成**單一離線互動 HTML 績效報表**（並支援匯出 Markdown 貼進 Notion 或 JSON 供程式串接），資料完全不上雲，絕不外洩任何策略或帳務隱私。

---

## 為什麼做 `fillsheet`？

1. **零外部套件相依**：純 Python 3.10+ 標準函式庫，安裝不到 1 秒，不再遇到 `pandas` / `numpy` / `matplotlib` 版本相衝問題。
2. **100% 離線保護隱私**：完全在本機執行、不連任何網路、產出的 HTML 也不載入任何外部 CDN，你的對帳單與交易明細永遠留在自己電腦裡。
3. **為真實成交紀錄設計**：直接對「一筆一筆的買賣成交紀錄」進行 **FIFO（先進先出）** 或 **移動平均成本** 撮合，支援分批進出、零股、放空、反手單與未平倉庫存統計。
4. **內建台股＆美股真實手續費與稅率**：
   - **台股 (`--market tw`)**：自動套用 `0.1425% × 券商折數`（預設 6 折，可自訂如 `--discount 0.28`）、無條件捨去至整數元、整股最低 NT$20／零股最低 NT$1；賣出證交稅自動區分 **一般個股 0.3%**、**同日現股當沖減半 0.15%**、**股票型 ETF（如 `0050`）0.1%**、**債券型 ETF（如 `00679B`）免稅 0%**。
   - **美股 (`--market us` / `us-ibkr`)**：支援零手續費券商與 IBKR 費率。
   - 明確呈現 **「手續費與稅金耗損（Cost Drag）」**——一眼看出到底有多少毛利被交易成本吃掉。
5. **解決台灣券商 CSV 亂碼與民國年痛點**：自動偵測 `UTF-8` / `Big5 (CP950)` 編碼、支援民國年日期（例如 `115/03/15`）、中文欄位名稱（`成交日期`、`股票代號`、`買賣別`、`張數`／`股數`、`成交單價`、`手續費`、`交易稅`），同時相容 **TradingView 回測匯出** 與 **IBKR 對帳單**。

---

## 快速開始

### 安裝

```bash
pip install git+https://github.com/zshi89/fillsheet.git
```

### 立即試跑範例

**台股範例（6 折手續費、初始資金 100 萬、繁體中文介面報表＋Markdown 摘要）：**

```bash
fillsheet examples/tw_trades.csv \
  --market tw \
  --discount 0.6 \
  --capital 1000000 \
  --lang zh \
  -o tw_report.html \
  --markdown tw_summary.md
```

**美股範例（零手續費、初始資金 5 萬美元）：**

```bash
fillsheet examples/us_trades.csv \
  --market us \
  --capital 50000 \
  -o us_report.html
```

跑完後直接用瀏覽器雙擊打開 `tw_report.html` 就能看到完整互動報表（支援深淺主題切換與列印存成 PDF）。

---

## 報表包含哪些分析？

- **核心績效總覽**：已實現淨損益、總報酬率與年化報酬（CAGR）、勝率與獲利因子（Profit Factor）、最大回撤（金額／%／最長水下天數）、單筆期望值與盈虧比、Sharpe / Sortino / Calmar。
- **淨損益 vs 稅費前毛損益曲線**：一眼對比手續費與證交稅長期累積的影響。
- **水下回撤曲線（Underwater Drawdown）**：追蹤每次跌破前高的風險承壓。
- **月度績效熱力圖**：年 × 月視覺化色塊與年度累計損益。
- **各標的損益貢獻與集中度**：找出真正幫你賺錢與拖累績效的股票。
- **持有天數 vs 報酬率散點圖**：檢視是否「賺錢抱不住、賠錢抱太久」。
- **平倉星期別績效**：週一至週五各日表現統計。
- **可搜尋、篩選、排序的完整平倉明細**＋**未平倉庫存清單**。

---

## 支援的 CSV 格式

最簡標準格式如下（`fee`、`tax`、`note` 皆可省略，省略時自動依 `--market` 試算）：

```csv
date,symbol,side,quantity,price,note
2026-01-06 09:15:00,2330,BUY,1000,1040,突破進場
2026-01-14 13:10:00,2330,SELL,1000,1115,停利出場
```

也可以直接吃台灣券商匯出的中文 CSV（即使檔案是 Big5 編碼、日期寫 `115/01/06`、股數寫成 `張數`）：

```csv
成交日期,股票代號,買賣別,張數,成交單價,手續費,交易稅,備註
115/01/06,2330 台積電,現買,1,1040,889,0,突破進場
115/01/14,2330 台積電,現賣,1,1115,953,3345,停利出場
```

> 若你的 CSV 內已經有券商實際扣款的 `手續費` 與 `交易稅`，`fillsheet` 會優先保留原始數字；如果想改用別家券商折數重新試算，加上 `--recalculate-fees` 即可。

---

## 在你的 Python 程式中呼叫

```python
from pathlib import Path
from fillsheet import analyze_csv, render_html

result = analyze_csv(
    "my_backtest_fills.csv",
    market="tw",
    discount=0.28,
    initial_capital=1_000_000,
)

print(f"淨損益: NT${result.metrics.net_pnl:,.0f}")
print(f"最大回撤: {result.metrics.max_drawdown_pct:.2f}%")
print(f"稅費耗損: {result.metrics.cost_drag_pct:.2f}%")

Path("audit.html").write_text(render_html(result, lang="zh"), encoding="utf-8")
```

---

## 授權條款

採用 [MIT License](LICENSE) 開源授權，歡迎自由使用、改進與提交 PR。
