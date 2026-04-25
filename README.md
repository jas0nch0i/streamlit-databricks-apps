# Streamlit Apps on Databricks — Currently Exploring

<p align="left">
  <img src="https://img.shields.io/badge/Streamlit-App%20UI-FF4B4B" />
  <img src="https://img.shields.io/badge/Databricks-Apps%20%2F%20SQL%20Warehouse-FF3621" />
  <img src="https://img.shields.io/badge/Python-Data%20Logic-3776AB" />
  <img src="https://img.shields.io/badge/Status-Local%20Mockups-orange" />
</p>

A working set of Streamlit apps built as **local mockups** for eventual deployment as Databricks Apps. Each app explores a different analyst-facing or operations-facing surface — internal tooling, queue triage, and platform cost monitoring.

> [!NOTE]
> These are **local prototypes**, not production Databricks Apps. They run against synthetic data and demonstrate the structure, UI, and logic that would map onto the Databricks Apps runtime. Deployment to Databricks is the next step.

---

## Why this exists

Databricks Apps (GA 2024) opens a new surface for analysts: hosted Python apps backed by SQL Warehouses, governed by Unity Catalog, billed via the Databricks platform. Streamlit is one of the supported frameworks.

The shift matters because it changes the question for analytics teams from *"Power BI or Tableau?"* to *"Power BI for executive reporting, Streamlit for analyst tooling and operational workflows."*

These apps are the testbed for that thesis.

---

## Apps in this repo

| App | What it does | Status |
|---|---|---|
| [`plan-review-triage`](./plan-review-triage) | Permit / plan-review queue triage with weighted scoring, team ops view, and editable rules | Mockup with screenshots |
| [`analyst-toolkit`](./analyst-toolkit) | Two analyst utilities — CSV/Excel explorer and multi-sheet auto-join | Mockup |
| [`databricks-cost-monitoring`](./databricks-cost-monitoring) | Reference toolkit for monitoring Streamlit / Databricks App spend (system tables, queries, dashboard layout) | Reference guide |

---

## What these mockups demonstrate

- **Streamlit UI patterns** — multi-tab layouts, cached data loaders, session-state handoff between tabs, form-gated expensive operations
- **Triage logic** — weighted scoring engine with adjustable weights, priority tiering, SLA-aware sorting
- **Operational UX** — queue worklists, team ops dashboards, configurable rules
- **Analyst utilities** — file ingestion, schema inspection, auto-detected joins, pivot + chart from arbitrary data
- **Cost discipline** — the reference toolkit (`databricks-cost-monitoring`) makes the cost story explicit before any of these gets deployed

---

## Tech stack

- **UI:** Streamlit
- **Data:** pandas (locally), Databricks SQL Warehouse (target deployment)
- **Auth + governance (target):** Databricks Apps + Unity Catalog
- **Caching:** `@st.cache_data` and `@st.cache_resource` per app
- **Synthetic data:** generated at runtime or bundled CSV / Excel

---

## Roadmap

- [x] Build local mockups with synthetic data
- [x] Sanitize and stage for portfolio
- [x] Reference cost-monitoring toolkit (system tables + dashboard layout)
- [ ] Deploy `plan-review-triage` as a Databricks App against a Unity Catalog dev schema
- [ ] Wire `analyst-toolkit` to a SQL Warehouse for live data ingestion
- [ ] Stand up the recommended monitoring AI/BI Dashboard in the same workspace
- [ ] Add governance + Unity Catalog notes per app

---

## Running locally

Each app folder includes its own `README.md` with run instructions. General pattern:

```bash
# from the app directory
python -m venv .venv
.venv\Scripts\activate           # Windows
pip install streamlit pandas openpyxl
streamlit run <app_file>.py
```

---

## Notes on data

All sample data in this repo is synthetic. No client, agency, project, or staff names appear in any code, sample data, or screenshots. The triage logic and operational structure are general-purpose patterns intended to demonstrate the approach, not a specific implementation.
