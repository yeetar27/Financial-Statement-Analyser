# 📊 Financial Statement Analyser

**Checks whether the numbers can be trusted, explained for beginners.**

Most tools only show whether a company is profitable. This one also checks the *quality* of the profit
(is it backed by real cash?) and teaches you what every number means. Built with Python + Streamlit + yfinance.

**Live site: https://fsanalyser.streamlit.app** (free, no sign-up)

![Overview page: a Trust Snapshot with three badges for earnings quality, manipulation risk and financial health](assets/02_overview.png)

> ⚠️ Educational purposes only. Not financial advice.

## What it does

- **Trust Snapshot:** three plain-English badges: is profit backed by real cash, is there manipulation risk (Beneish M-score), and is the company financially healthy (Piotroski F-score, Altman Z-score).
- **The numbers:** income statement, balance sheet and cash flow; margins, ROE and ROA with a DuPont breakdown; free cash flow; quarterly and trailing-twelve-month views.
- **Compare:** two stocks head to head, a company against its industry peers, or up to three stocks.
- **Learn:** a searchable glossary and methodology, so every score is explained from scratch.
- **Optional AI Summary** that explains the results in plain English (never gives buy or sell advice).

Works for US and Singapore (`.SI`) tickers; anything Yahoo Finance does not provide is shown as N/A instead of breaking.

---

## 1. Install and run

You need Python 3.10 or newer.

```bash
# 1. open a terminal in this folder, then (recommended) make a virtual environment
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate

# 2. install the libraries
pip install -r requirements.txt

# 3. start the website
streamlit run app.py
```
Your browser opens at http://localhost:8501. Type a ticker (e.g. `AAPL`, or `D05.SI` for DBS) in the box at the top of the page.

**Optional AI Summary page** (Analyse > AI Summary; it only works once a key is added, up to 5 summaries per visitor, and each company is cached for a day): copy `.env.example` to `.env`, paste your OpenRouter key after `OPENROUTER_API_KEY=`, restart.
Without a key the app works fully; only the AI button is disabled.

**Try it without internet:** `streamlit run tests/demo_offline.py` uses fake data (tickers `AAPL`, `D05.SI`, `WEAK`, `SPARSE`).
**Run the tests:** `python tests/test_offline.py` (offline) and `python tests/live_check.py AAPL D05.SI` (real data).

## 2. What each file does (in simple terms)

| File | What it does |
|---|---|
| `app.py` | **The website.** Layout only: the website pages and the navigation bar. No formulas here. Start reading here. |
| `data.py` | **Fetching.** Downloads statements from Yahoo Finance (cached for 1 hour), then tidies Yahoo's row names into one clean table. If Yahoo renames a row, fix the `ALIASES` list. |
| `ratios.py` | **The 8 classic ratios** (margins, ROE, ROA, current ratio, debt-to-equity, growth), their green/amber/red thresholds, and the **DuPont split of ROE**. |
| `cashflow.py` | **Free cash flow:** FCF, FCF margin, FCF conversion, capex intensity, capex ÷ depreciation. |
| `quarterly.py` | **Quarterly & TTM:** adds up the latest 4 quarters for a more up-to-date view than the annual report. |
| `peers.py` | **Industry peer comparison:** your company vs the median of up to 5 peers. Edit the hand-written peer lists at the top of this file. |
| `quality.py` | **Earnings quality:** cash conversion, accruals, the 4 red-flag checks, the Beneish M-score, and two of the three Trust Snapshot badges. |
| `scores.py` | **Health scores:** Piotroski F-score, Altman Z-score, and the third badge. |
| `summary.py` | Turns the numbers into plain-English **strengths and warning signs** (simple if-statements, no AI). |
| `ai_summary.py` | **Optional** AI commentary through OpenRouter. Sends only calculated numbers; told never to give buy/sell advice. |
| `analysis.py` | The **conductor**: runs everything above in order and bundles the results for `app.py`. |
| `utils.py` | Small helpers: safe division, the `Metric` box (number + reason it is N/A), traffic-light logic, formatting. |
| `content.py` | **All the teaching text:** glossary, "Explain it simply" texts, methodology notes, disclaimer. Edit the words here without touching calculations. |
| `charts.py` | All Plotly charts. |
| `components.py` | Reusable screen pieces: CSS, badges, cards. |
| `requirements.txt` | Libraries to install. |
| `.env.example` | Template for your optional OpenRouter key. |
| `tests/` | `fixtures.py` (fake yfinance-shaped data), `test_offline.py`, `demo_offline.py`, `live_check.py`. |

**Where to tweak things:** thresholds → `RATIOS` in `ratios.py` and the `rate_*` functions in `quality.py`;
explanations → `content.py`; colours → `charts.py` / `components.py`.

## 3. Deploy free on Streamlit Community Cloud

1. Create a free account at https://github.com and make a **new public repository**.
2. Upload all files in this folder (keep `app.py` in the top level). **Do not upload `.env`**; the `.gitignore` already blocks it.
3. Go to https://share.streamlit.io and sign in with GitHub.
4. Click **Create app**, choose your repository and branch, set **Main file path** to `app.py`, then **Deploy**.
5. *(Optional AI)* In the app's **Settings → Secrets**, add:
   ```toml
   OPENROUTER_API_KEY = "your-key-here"
   ```
   (Streamlit exposes secrets as environment variables, which is what `ai_summary.py` reads.)
6. You get a public link like `https://your-app-name.streamlit.app`.

If Yahoo Finance rate-limits the shared cloud servers you may sometimes see a "could not reach Yahoo" message. Wait a minute and retry.

## 4. Limits to remember

Quarterly data: Yahoo usually gives only 4-5 quarters, and some companies (e.g. many in Singapore) report half-yearly, so the Quarterly tab may show N/A.
Peer lists are hand-picked and may not be truly comparable; edit them in `peers.py` or type your own tickers in the app.
Yahoo data can be incomplete or restated; US and Singapore companies use different accounting standards;
all thresholds are rules of thumb; Beneish and Altman do **not** suit banks and insurers. See the in-app **Methodology** tab.


## How the website is organised (multi-page)

| File | What it does |
|---|---|
| `app.py` | Entry point: sets up the page list and the top navigation bar |
| `views.py` | One small function per page (Home, Overview, Ratios, ... About) |
| `sections.py` | What each page shows (the content that used to be tabs) |
| `shell.py` | Shared pieces: side menu, ticker box, page header, Back/Next, footer |
| `components.py` | The Clean light CSS and small UI pieces |
| `assets/` | `icon.png` (browser tab icon) and `logo.svg` |
| `.streamlit/config.toml` | Light theme colours (keep this folder, it must be named exactly `.streamlit`) |

Pages: **Home**, **Analyse** (Overview, Statements, Ratios, DuPont, Trust Checks, Health Scores, Red Flags & Summary,
Free Cash Flow, Quarterly & TTM), **Compare** (Two stocks, Vs peers, Up to 3 stocks), **Learn** (Glossary, Methodology), **About**.
