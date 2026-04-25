# Analyst Toolkit

Two small Streamlit utilities that solve recurring analyst friction — fast file exploration and multi-sheet auto-join.

> [!NOTE]
> Local mockups. Both apps are written so they could be deployed as Databricks Apps with the file uploader replaced by a SQL Warehouse query and the cached loader pointed at a Unity Catalog table.

---

## Apps

### `docuploader.py` — CSV / Excel Explorer

![CSV Explorer](./images/02-csv-explorer-intro.png)

Drop in a CSV or Excel file and get an immediate tabbed view: preview, schema, filter (with type-aware widgets), and stats (numeric summary + quick chart).

**What it does**
- Reads CSV or `.xlsx` directly from the upload widget — no save-to-disk
- Type-aware filter — slider for numeric columns, multiselect for categorical
- Caps multiselect at 200 unique values to protect the browser
- Filtered slice is downloadable as CSV in one click
- Numeric summary + histogram / line / top-20 bar chart on any numeric column

**Why it's useful**
- Fastest path from "stakeholder sent me a CSV" to "let me check what's in it"
- Replaces the first 10 minutes of every ad-hoc analysis (read, eyeball, filter, export)
- The same UX scales to a Databricks SQL Warehouse — swap the `pd.read_csv` for `spark.sql(...)` and the rest of the app is unchanged

---

### `multisheetjoin.py` — Multi-Sheet Excel Joiner

![Multi-Sheet Joiner](./images/01-multisheet-joiner-intro.png)

Drop in an `.xlsx` with multiple sheets. The app picks a fact table (defaults to the largest), then auto-detects join keys by comparing column names *and* value overlap across sheets. You select which suggested joins to apply, and it builds a merged frame you can preview, filter, pivot, chart, and export.

**What it does**
- Heuristic fact-table selection (largest sheet by row count)
- Join-key suggestions ranked by **confidence** = overlap as a fraction of the smaller key set
- Row-count sanity check after merge — warns if the join inflated rows (duplicate keys in a lookup)
- Filter / pivot / chart / export tabs share state via `st.session_state`
- All loads cached with `@st.cache_data` so re-runs don't re-read the file

**Why it's useful**
- The "I have a workbook with 5 tabs and need them joined" task is easily 30+ minutes of manual VLOOKUP / Power Query setup
- Multi-sheet workbooks land in analyst inboxes constantly — this app turns it into a 30-second flow
- The confidence ranking surfaces bad data quality (low overlap = renamed values, type mismatches, partial coverage)

---

## Tech stack

- **UI:** Streamlit (multi-tab + multi-step wizard layout)
- **Data:** pandas, Excel via `openpyxl`
- **State:** `@st.cache_data` for loaders, `st.session_state` for cross-tab handoff

---

## Run locally

```bash
python -m venv .venv
.venv\Scripts\activate
pip install streamlit pandas openpyxl
streamlit run docuploader.py        # or multisheetjoin.py
```

---

## Notes on data

No bundled data — the apps read whatever you upload. Recommended test path: drop in any small CSV (`docuploader.py`) or any multi-sheet workbook with shared key columns (`multisheetjoin.py`).
