# Databricks Streamlit Cost Monitoring Toolkit

A reference guide for monitoring the cost of Streamlit apps (and Databricks Apps in general) on the Databricks platform. Includes SQL queries against system tables, budget setup, tagging strategy, and a recommended monitoring dashboard.

---

## Why this matters

Streamlit apps on Databricks bill differently from AI/BI Dashboards:

- **AI/BI Dashboards** bill only when queries run (cached viewing is ~free)
- **Streamlit apps** bill continuously while running, plus every widget interaction can re-trigger SQL queries

Without monitoring, a poorly-cached Streamlit app can quietly 10x your warehouse spend. This toolkit helps you catch that before your CFO does.

---

## Prerequisites — Enable system tables

Before any of these queries work, your workspace admin must enable the relevant system tables (they're opt-in but free):

| System table | Purpose |
|---|---|
| `system.billing.usage` | Billable usage records |
| `system.billing.list_prices` | SKU pricing |
| `system.compute.warehouses` | Warehouse metadata |
| `system.query.history` | Query-level detail (verify availability) |
| `system.access.audit` | User actions, app starts/stops |

**How to enable:**
- Account Console → Metastores → System Schemas
- Or via the SystemSchemas API
- Must be run by an account admin, one time per metastore
- Docs: https://docs.databricks.com/en/admin/system-tables/

**After enabling**, ensure your user has `USE SCHEMA` permission on the relevant `system.*` schemas.

---

## Query 1 — Total spend by Databricks App (last 30 days)

Headline dashboard number: "how much did each app cost me this month?"

```sql
WITH app_usage AS (
    SELECT
        usage_metadata.app_name AS app_name,
        usage_metadata.app_id AS app_id,
        DATE(usage_start_time) AS usage_date,
        SUM(usage_quantity) AS total_dbus,
        SUM(usage_quantity * lp.pricing.default) AS estimated_cost_usd
    FROM system.billing.usage u
    LEFT JOIN system.billing.list_prices lp
        ON u.sku_name = lp.sku_name
        AND u.usage_start_time BETWEEN lp.price_start_time AND COALESCE(lp.price_end_time, CURRENT_TIMESTAMP())
    WHERE billing_origin_product = 'APPS'
        AND usage_start_time >= CURRENT_DATE() - INTERVAL 30 DAYS
    GROUP BY ALL
)
SELECT
    app_name,
    SUM(total_dbus) AS dbus_30d,
    ROUND(SUM(estimated_cost_usd), 2) AS est_cost_usd_30d,
    ROUND(SUM(estimated_cost_usd) / 30, 2) AS avg_daily_cost_usd,
    COUNT(DISTINCT usage_date) AS active_days
FROM app_usage
GROUP BY app_name
ORDER BY est_cost_usd_30d DESC;
```

**What to watch:**
- Apps with `active_days = 30/30` → always-on, candidates for auto-stop policies
- High `avg_daily_cost_usd` on low-usage apps → over-provisioned

---

## Query 2 — SQL Warehouse cost attribution

Warehouse cost is usually the biggest driver (not app hosting). This exposes what's burning DBUs.

```sql
SELECT
    usage_metadata.warehouse_id AS warehouse_id,
    identity_metadata.run_as AS run_as_identity,  -- Often the app's service principal
    DATE(usage_start_time) AS usage_date,
    SUM(usage_quantity) AS dbus,
    ROUND(SUM(usage_quantity * lp.pricing.default), 2) AS est_cost_usd
FROM system.billing.usage u
LEFT JOIN system.billing.list_prices lp
    ON u.sku_name = lp.sku_name
    AND u.usage_start_time BETWEEN lp.price_start_time AND COALESCE(lp.price_end_time, CURRENT_TIMESTAMP())
WHERE billing_origin_product IN ('SQL', 'JOBS')
    AND sku_name LIKE '%SQL%'
    AND usage_start_time >= CURRENT_DATE() - INTERVAL 7 DAYS
GROUP BY ALL
ORDER BY usage_date DESC, est_cost_usd DESC;
```

**What to watch:**
- Your app's service principal showing up as a top spender → caching strategy needs work
- Consistent daily cost with no weekend drop-off → app not auto-stopping

---

## Query 3 — Per-query detail from an app's service principal

Exposes "my app is firing 500 queries an hour" before it becomes a billing surprise.

Replace `<app-service-principal-id>` with your app's service principal.

```sql
SELECT
    statement_id,
    executed_by,
    statement_text,
    execution_status,
    start_time,
    end_time,
    total_duration_ms,
    compilation_duration_ms,
    execution_duration_ms,
    read_bytes,
    read_rows,
    spilled_local_bytes,
    warehouse_id
FROM system.query.history
WHERE executed_by = '<app-service-principal-id>'
    AND start_time >= CURRENT_DATE() - INTERVAL 1 DAY
ORDER BY start_time DESC
LIMIT 200;
```

**Red flags to look for:**
- Same `statement_text` firing dozens of times per hour → missing `@st.cache_data`
- `total_duration_ms > 5000` on frequent queries → needs SQL tuning or pre-aggregation
- `read_rows` in the millions → pulling raw fact data into pandas instead of pre-aggregating

---

## Query 4 — Aggregate query behavior (the money query)

Groups queries by their text so you can spot duplicates — the single most valuable query in this toolkit.

```sql
SELECT
    SUBSTRING(statement_text, 1, 120) AS query_snippet,
    COUNT(*) AS execution_count,
    ROUND(AVG(total_duration_ms) / 1000.0, 2) AS avg_duration_sec,
    ROUND(SUM(total_duration_ms) / 1000.0 / 60.0, 2) AS total_runtime_min,
    SUM(read_rows) AS total_rows_read
FROM system.query.history
WHERE executed_by = '<app-service-principal-id>'
    AND start_time >= CURRENT_DATE() - INTERVAL 7 DAYS
GROUP BY query_snippet
HAVING execution_count > 5
ORDER BY total_runtime_min DESC
LIMIT 50;
```

**If you see** the same `SELECT ... FROM sales WHERE region = ?` running 500 times this week with near-identical durations, that's a cache miss you can fix in 2 lines of Python:

```python
@st.cache_data(ttl=3600)
def get_sales_by_region(region):
    return pd.read_sql(f"SELECT * FROM sales WHERE region = '{region}'", conn)
```

---

## Query 5 — App start/stop audit trail

Track when apps are actually running — useful for "should this auto-stop?" decisions.

```sql
SELECT
    event_date,
    action_name,
    request_params.app_name AS app_name,
    user_identity.email AS triggered_by,
    event_time
FROM system.access.audit
WHERE service_name = 'apps'
    AND action_name IN ('startApp', 'stopApp', 'deployApp', 'updateApp')
    AND event_date >= CURRENT_DATE() - INTERVAL 30 DAYS
ORDER BY event_time DESC;
```

**What to watch:**
- Apps that get started but never stopped manually → need auto-stop config
- Apps that get deployed but rarely triggered → candidates for decommissioning

---

## Proactive protection — Budget alerts

System tables are great for after-the-fact analysis. For **proactive** protection, configure Databricks Budget Policies before deploying:

1. Account Console → Usage → Budgets → Create budget
2. Scope to specific workspace, app, or tag
3. Set threshold (e.g., $50/month for a prototype app)
4. Configure email alerts at 50%, 80%, 100% of budget

**Do this on day 1 of deployment, not after the first surprise bill.**

---

## Tagging strategy for clean attribution

Tag every resource when you deploy it. Tags flow into `system.billing.usage.custom_tags` and make cost attribution trivial.

### Suggested tag schema

| Tag | Example values |
|---|---|
| `environment` | `dev` / `prod` |
| `owner` | `<team-email>` |
| `purpose` | `streamlit-app` / `ai-bi-dashboard` / `etl` / `adhoc` |
| `cost_center` | `<dept-code>` |
| `project` | `<project-name>` |

### Filtering queries by tag

Any query above can be filtered:

```sql
WHERE custom_tags.purpose = 'streamlit-app'
  AND custom_tags.environment = 'prod'
```

---

## Recommended monitoring dashboard

Once you've run these ad-hoc, build a small **AI/BI Dashboard** (native tool, near-zero hosting cost) to surface these continuously.

### Suggested layout

1. **Top card** — total app + warehouse spend (current month)
2. **Line chart** — daily cost by app (last 90 days)
3. **Table** — top 10 most-executed queries per app (catches cache issues)
4. **Table** — apps with 0 users but non-zero cost (orphaned always-on apps)
5. **Alert** — any app exceeding 20% of its monthly budget

---

## Cost control playbook

Levers that make or break Streamlit cost on Databricks, ordered by impact:

### 1. Aggressive caching (#1 lever)

```python
@st.cache_data(ttl=3600)  # cache for 1 hour
def get_sales_data():
    return pd.read_sql("SELECT * FROM sales", conn)
```

Can reduce query costs by 90%+ for dashboard-style apps.

### 2. Configure app auto-stop

Set apps to stop after X minutes of inactivity. Don't pay to host a weekly-use tool 24/7.

### 3. Use Serverless SQL Warehouses with short auto-stop

- Auto-stop at 5–10 minutes idle
- Spins up fast, stops fast
- Pay only for actual query time

### 4. Pre-aggregate in the lakehouse, not in the app

Don't pull 10M rows into Streamlit and filter in pandas. Push `GROUP BY` to SQL, return 1K rows.

### 5. Use `st.cache_resource` for connections

Connection objects should cache once and live for the app's lifetime. Don't recreate on every rerun.

```python
@st.cache_resource
def get_connection():
    return create_connection()
```

### 6. Wrap expensive operations in `st.form()`

Wrap expensive queries so they only fire on explicit user submit, not on every widget change:

```python
with st.form("filters"):
    region = st.selectbox("Region", options=regions)
    date_range = st.date_input("Date range")
    submitted = st.form_submit_button("Apply")

if submitted:
    data = run_expensive_query(region, date_range)
```

---

## Operating advice

- **Run Query 4 weekly** for the first month after deploying any Streamlit app. That's where you catch caching mistakes early.
- **Assume caching is worse than you think.** Query history doesn't lie.
- **Don't optimize prematurely, but instrument early.** Deploy with tags, system tables enabled, and budget alerts from day 1.
- **For RAG/LLM apps**, model serving costs stack on top of app + warehouse costs. Monitor those endpoints separately.

---

## Quick reference — cost model mental model

> **AI/BI Dashboards** are like streaming a TV show — cheap per viewer because the CDN caches it.
>
> **Streamlit apps** are like a video call — you pay for the compute as long as the call is up, whether anyone's actively talking or not.

Both have their place. Know which one you're using before you build it.

---

## Checklist before deploying any Streamlit app to production

- [ ] System tables enabled (`billing`, `compute`, `query`, `access`)
- [ ] Budget policy configured with email alerts
- [ ] App tagged with `environment`, `owner`, `purpose`, `cost_center`, `project`
- [ ] SQL Warehouse tagged and configured for serverless with short auto-stop
- [ ] `@st.cache_data` on every query function
- [ ] `@st.cache_resource` on connection objects
- [ ] Expensive queries wrapped in `st.form()` or triggered by explicit button
- [ ] App auto-stop configured for idle timeout
- [ ] Monitoring dashboard built (Query 1, 2, 4 at minimum)
- [ ] Weekly review of Query 4 for first month post-launch
