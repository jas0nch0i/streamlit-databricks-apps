"""
Building & Safety — Plan Review Triage Dashboard
Chunk 2: Full build. All three tabs functional.
"""
import pandas as pd
import streamlit as st

# =============================================================================
# PAGE CONFIG
# =============================================================================
st.set_page_config(
    page_title="Plan Review Triage",
    page_icon="🏗️",
    layout="wide",
)

# =============================================================================
# TRIAGE SCORING ENGINE
# =============================================================================
DEFAULT_WEIGHTS = {
    "sla_urgency":      40,
    "resubmittal":      20,
    "dwelling_units":   15,
    "valuation":         5,
    "complexity":       10,
    "staleness":        10,
}

WEIGHT_DESCRIPTIONS = {
    "sla_urgency":    "How close to (or past) the SLA deadline — overdue cases score highest",
    "resubmittal":    "Review cycle 2 or 3 — these are usually quick to finish",
    "dwelling_units": "Number of housing units — prioritize housing production",
    "valuation":      "Project valuation in USD — bigger projects signal higher impact",
    "complexity":     "Number of disciplines involved — multi-discipline needs coordination",
    "staleness":      "Days since last activity — catch cases sitting idle",
}


def compute_triage_score(df: pd.DataFrame, weights: dict) -> pd.DataFrame:
    """Adds triage_score, priority_tier, and derived date columns."""
    today = pd.Timestamp.today().normalize()
    df = df.copy()
    df["sla_deadline"] = pd.to_datetime(df["sla_deadline"])
    df["last_activity_date"] = pd.to_datetime(df["last_activity_date"])
    df["submit_date"] = pd.to_datetime(df["submit_date"])

    df["days_to_sla"] = (df["sla_deadline"] - today).dt.days
    df["days_since_activity"] = (today - df["last_activity_date"]).dt.days
    df["age_days"] = (today - df["submit_date"]).dt.days

    # Normalize signals to 0-1
    sla_score = ((20 - df["days_to_sla"].clip(-10, 20)) / 30).clip(0, 1)
    resub_score = ((df["review_cycle"] - 1) / 2).clip(0, 1)
    du_score = (df["dwelling_units"].clip(0, 50) / 50)
    val_score = (df["valuation_usd"].clip(0, 5_000_000) / 5_000_000)
    complexity_score = (df["n_disciplines"] / 5).clip(0, 1)
    stale_score = ((df["days_since_activity"] - 7).clip(0, 30) / 30)

    df["triage_score"] = (
        sla_score * weights["sla_urgency"]
        + resub_score * weights["resubmittal"]
        + du_score * weights["dwelling_units"]
        + val_score * weights["valuation"]
        + complexity_score * weights["complexity"]
        + stale_score * weights["staleness"]
    ).round(1)

    def tier(row):
        if row["days_to_sla"] < 0:
            return "🔴 Overdue"
        if row["days_to_sla"] <= 3:
            return "🟠 At Risk"
        if row["triage_score"] >= 40:
            return "🟡 High"
        return "🟢 Normal"

    df["priority_tier"] = df.apply(tier, axis=1)
    return df


# =============================================================================
# DATA LOADING
# =============================================================================
@st.cache_data
def load_csv(file) -> pd.DataFrame:
    return pd.read_csv(file)


# =============================================================================
# SIDEBAR — DATA SOURCE
# =============================================================================
st.sidebar.title("🏗️ Plan Review Triage")
st.sidebar.caption("Building & Safety — prototype")

data_source = st.sidebar.radio(
    "Data source",
    ["Use sample data", "Upload CSV"],
)

if data_source == "Upload CSV":
    upload = st.sidebar.file_uploader("Plan review queue export (CSV)", type=["csv"])
    if upload is None:
        st.info("👈 Upload a CSV in the sidebar to begin.")
        st.stop()
    raw_df = load_csv(upload)
else:
    try:
        raw_df = load_csv("plan_review_queue.csv")
    except FileNotFoundError:
        st.error("Sample file `plan_review_queue.csv` not found. Run `python generate_data.py` first.")
        st.stop()

# Initialize weights in session state
if "weights" not in st.session_state:
    st.session_state.weights = DEFAULT_WEIGHTS.copy()

# Compute scores (recomputes whenever weights change)
df = compute_triage_score(raw_df, st.session_state.weights)

# Sidebar data summary
st.sidebar.divider()
st.sidebar.markdown("**Data loaded**")
st.sidebar.write(f"📋 {len(df)} cases")
st.sidebar.write(f"👷 {df['reviewer'].nunique()} reviewers")
st.sidebar.write(f"🏘️ {df['case_type'].nunique()} case types")

# =============================================================================
# MAIN — TABS
# =============================================================================
tab_worklist, tab_ops, tab_rules = st.tabs(
    ["🎯 My Worklist", "📊 Team Ops", "⚙️ Rules & Intake"]
)

# -----------------------------------------------------------------------------
# TAB 1 — MY WORKLIST
# -----------------------------------------------------------------------------
with tab_worklist:
    st.subheader("🎯 Reviewer Worklist")
    st.caption("Ranked by triage score. Highest priority first.")

    col1, col2, col3 = st.columns([2, 2, 2])
    with col1:
        selected_reviewer = st.selectbox(
            "Reviewer",
            options=["(All reviewers)"] + sorted(df["reviewer"].unique().tolist()),
        )
    with col2:
        status_filter = st.multiselect(
            "Status filter",
            options=sorted(df["status"].unique()),
            default=[s for s in df["status"].unique() if s != "On Hold"],
        )
    with col3:
        priority_filter = st.multiselect(
            "Priority tier",
            options=["🔴 Overdue", "🟠 At Risk", "🟡 High", "🟢 Normal"],
            default=["🔴 Overdue", "🟠 At Risk", "🟡 High", "🟢 Normal"],
        )

    work = df.copy()
    if selected_reviewer != "(All reviewers)":
        work = work[work["reviewer"] == selected_reviewer]
    work = work[work["status"].isin(status_filter)]
    work = work[work["priority_tier"].isin(priority_filter)]
    work = work.sort_values("triage_score", ascending=False)

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Cases in view", len(work))
    k2.metric("🔴 Overdue", int((work["priority_tier"] == "🔴 Overdue").sum()))
    k3.metric("🟠 At Risk", int((work["priority_tier"] == "🟠 At Risk").sum()))
    k4.metric("Avg days to SLA",
              f"{work['days_to_sla'].mean():.0f}" if len(work) else "—")

    st.divider()

    display_cols = [
        "priority_tier", "plan_number", "case_type", "status",
        "reviewer", "days_to_sla", "days_since_activity",
        "review_cycle", "n_disciplines", "dwelling_units",
        "valuation_usd", "triage_score", "address",
    ]

    if work.empty:
        st.warning("No cases match the selected filters.")
    else:
        st.dataframe(
            work[display_cols].rename(columns={
                "priority_tier": "Priority",
                "plan_number": "Plan #",
                "case_type": "Type",
                "status": "Status",
                "reviewer": "Reviewer",
                "days_to_sla": "Days to SLA",
                "days_since_activity": "Days idle",
                "review_cycle": "Cycle",
                "n_disciplines": "# Disc.",
                "dwelling_units": "Units",
                "valuation_usd": "Valuation",
                "triage_score": "Score",
                "address": "Address",
            }),
            use_container_width=True,
            hide_index=True,
            column_config={
                "Valuation": st.column_config.NumberColumn(format="$%d"),
                "Score": st.column_config.ProgressColumn(
                    min_value=0, max_value=100, format="%.1f"),
            },
        )

        st.download_button(
            "⬇️ Download this worklist (CSV)",
            data=work[display_cols].to_csv(index=False).encode("utf-8"),
            file_name=f"worklist_{selected_reviewer.replace(' ', '_')}.csv",
            mime="text/csv",
        )

        with st.expander(f"👀 Inspect top-ranked case: {work.iloc[0]['plan_number']}"):
            top = work.iloc[0]
            st.json({
                "Plan #": top["plan_number"],
                "Project #": top["project_number"],
                "Case type": top["case_type"],
                "Reviewer": top["reviewer"],
                "Priority": top["priority_tier"],
                "Triage score": top["triage_score"],
                "Days to SLA": int(top["days_to_sla"]),
                "Days idle": int(top["days_since_activity"]),
                "Review cycle": int(top["review_cycle"]),
                "Disciplines": top["disciplines"],
                "Dwelling units": int(top["dwelling_units"]),
                "Valuation": f"${int(top['valuation_usd']):,}",
                "APN": top["apn"],
                "Address": top["address"],
                "Applicant": top["applicant"],
                "Description": top["project_description"],
            })

# -----------------------------------------------------------------------------
# TAB 2 — TEAM OPS (supervisor view)
# -----------------------------------------------------------------------------
with tab_ops:
    st.subheader("📊 Team Operations Dashboard")
    st.caption("Cross-team view: workload balance, SLA risk, aging cases.")

    # Apply same status filter for fair comparison — but include all by default
    status_options = sorted(df["status"].unique())
    ops_status = st.multiselect(
        "Include statuses",
        options=status_options,
        default=[s for s in status_options if s != "On Hold"],
        key="ops_status",
    )
    ops_df = df[df["status"].isin(ops_status)].copy()

    # --- Top KPI row ---
    total = len(ops_df)
    overdue = int((ops_df["priority_tier"] == "🔴 Overdue").sum())
    at_risk = int((ops_df["priority_tier"] == "🟠 At Risk").sum())
    high    = int((ops_df["priority_tier"] == "🟡 High").sum())
    avg_age = ops_df["age_days"].mean() if total else 0
    avg_idle = ops_df["days_since_activity"].mean() if total else 0

    k1, k2, k3, k4, k5, k6 = st.columns(6)
    k1.metric("Total open", total)
    k2.metric("🔴 Overdue", overdue, delta=f"{(overdue/total*100):.0f}%" if total else "—",
              delta_color="inverse")
    k3.metric("🟠 At risk (≤3d)", at_risk)
    k4.metric("🟡 High priority", high)
    k5.metric("Avg age (days)", f"{avg_age:.0f}")
    k6.metric("Avg idle (days)", f"{avg_idle:.0f}")

    st.divider()

    # --- Workload by reviewer ---
    c1, c2 = st.columns([3, 2])

    with c1:
        st.markdown("**Workload by reviewer**")
        st.caption("Stacked by priority tier — spot imbalance at a glance.")
        workload = (
            ops_df.groupby(["reviewer", "priority_tier"])
                  .size()
                  .unstack(fill_value=0)
        )
        # Order columns by severity
        priority_order = ["🔴 Overdue", "🟠 At Risk", "🟡 High", "🟢 Normal"]
        workload = workload.reindex(columns=[p for p in priority_order if p in workload.columns], fill_value=0)
        workload = workload.sort_values(
            by=[c for c in priority_order if c in workload.columns],
            ascending=False,
        )
        st.bar_chart(workload, height=320)

    with c2:
        st.markdown("**Cases by type**")
        st.caption("Distribution of active work across case types.")
        by_type = ops_df["case_type"].value_counts()
        st.bar_chart(by_type, height=320)

    st.divider()

    # --- SLA risk breakdown by reviewer ---
    st.markdown("**SLA risk by reviewer**")
    st.caption("Overdue and at-risk counts per person. Red bars = intervention needed.")

    risk_summary = (
        ops_df.assign(
            overdue=lambda x: (x["priority_tier"] == "🔴 Overdue").astype(int),
            at_risk=lambda x: (x["priority_tier"] == "🟠 At Risk").astype(int),
            total=1,
        )
        .groupby("reviewer")
        .agg(
            total=("total", "sum"),
            overdue=("overdue", "sum"),
            at_risk=("at_risk", "sum"),
            avg_score=("triage_score", "mean"),
            avg_days_to_sla=("days_to_sla", "mean"),
        )
        .round(1)
        .sort_values("overdue", ascending=False)
    )

    st.dataframe(
        risk_summary,
        use_container_width=True,
        column_config={
            "total": "Total cases",
            "overdue": st.column_config.NumberColumn("🔴 Overdue", format="%d"),
            "at_risk": st.column_config.NumberColumn("🟠 At risk", format="%d"),
            "avg_score": st.column_config.NumberColumn("Avg triage score", format="%.1f"),
            "avg_days_to_sla": st.column_config.NumberColumn("Avg days to SLA", format="%.1f"),
        },
    )

    st.divider()

    # --- Top 10 most critical cases across the team ---
    st.markdown("**🚨 Top 10 most critical cases (team-wide)**")
    st.caption("Highest-scoring open cases — supervisor's intervention list.")

    top10 = ops_df.sort_values("triage_score", ascending=False).head(10)
    st.dataframe(
        top10[[
            "priority_tier", "plan_number", "case_type", "reviewer",
            "status", "days_to_sla", "review_cycle", "dwelling_units",
            "valuation_usd", "triage_score",
        ]].rename(columns={
            "priority_tier": "Priority",
            "plan_number": "Plan #",
            "case_type": "Type",
            "reviewer": "Assigned to",
            "status": "Status",
            "days_to_sla": "Days to SLA",
            "review_cycle": "Cycle",
            "dwelling_units": "Units",
            "valuation_usd": "Valuation",
            "triage_score": "Score",
        }),
        use_container_width=True,
        hide_index=True,
        column_config={
            "Valuation": st.column_config.NumberColumn(format="$%d"),
            "Score": st.column_config.ProgressColumn(
                min_value=0, max_value=100, format="%.1f"),
        },
    )

    # --- Aging distribution ---
    st.divider()
    st.markdown("**Case aging distribution**")
    st.caption("How old are cases in the queue? Long tail = backlog.")
    aging_bins = pd.cut(
        ops_df["age_days"],
        bins=[-1, 7, 14, 30, 60, 9999],
        labels=["0-7 days", "8-14 days", "15-30 days", "31-60 days", "60+ days"],
    )
    aging_counts = aging_bins.value_counts().sort_index()
    st.bar_chart(aging_counts, height=240)

# -----------------------------------------------------------------------------
# TAB 3 — RULES & INTAKE (live weight tuning)
# -----------------------------------------------------------------------------
with tab_rules:
    st.subheader("⚙️ Triage Rules & Intake")
    st.caption(
        "Tune the scoring weights to match your organization's priorities. "
        "Changes apply immediately across all tabs."
    )

    col_left, col_right = st.columns([2, 1])

    with col_left:
        st.markdown("**Scoring weights**")
        st.caption("Higher weight = signal has more influence on priority rank.")

        new_weights = {}
        for key, default in DEFAULT_WEIGHTS.items():
            new_weights[key] = st.slider(
                label=key.replace("_", " ").title(),
                min_value=0,
                max_value=60,
                value=st.session_state.weights[key],
                step=5,
                help=WEIGHT_DESCRIPTIONS[key],
                key=f"slider_{key}",
            )

        # Buttons row
        bc1, bc2, bc3 = st.columns(3)
        if bc1.button("✅ Apply weights", type="primary", use_container_width=True):
            st.session_state.weights = new_weights
            st.rerun()
        if bc2.button("↩️ Reset to defaults", use_container_width=True):
            st.session_state.weights = DEFAULT_WEIGHTS.copy()
            st.rerun()
        bc3.download_button(
            "⬇️ Export weights",
            data=pd.Series(st.session_state.weights).to_json(indent=2),
            file_name="triage_weights.json",
            mime="application/json",
            use_container_width=True,
        )

    with col_right:
        st.markdown("**Active weights**")
        total_w = sum(st.session_state.weights.values())
        for k, v in st.session_state.weights.items():
            pct = (v / total_w * 100) if total_w else 0
            st.progress(v / 60, text=f"{k.replace('_', ' ').title()}: {v} ({pct:.0f}%)")

        st.divider()
        st.markdown("**How scoring works**")
        st.caption(
            "Each case is scored 0–100 based on six signals. "
            "Weights determine how much each signal contributes. "
            "Priority tier is then assigned by score + SLA status."
        )

    st.divider()

    # Scoring transparency — show the math for one example case
    st.markdown("**🔍 Scoring transparency — example case**")
    st.caption("Pick any case to see how its score was calculated.")

    example_plan = st.selectbox(
        "Case to inspect",
        options=df.sort_values("triage_score", ascending=False)["plan_number"].tolist()[:50],
        help="Top 50 cases by score.",
    )
    example = df[df["plan_number"] == example_plan].iloc[0]

    # Recompute individual component scores for transparency
    sla_component = max(0, min(1, (20 - max(-10, min(20, example["days_to_sla"]))) / 30))
    resub_component = max(0, min(1, (example["review_cycle"] - 1) / 2))
    du_component = min(50, example["dwelling_units"]) / 50
    val_component = min(5_000_000, example["valuation_usd"]) / 5_000_000
    complexity_component = min(1, example["n_disciplines"] / 5)
    stale_component = max(0, min(30, example["days_since_activity"] - 7)) / 30

    transparency = pd.DataFrame([
        {"Signal": "SLA urgency",   "Raw value": f"{example['days_to_sla']} days",      "Component (0-1)": round(sla_component, 2),        "Weight": st.session_state.weights["sla_urgency"],   "Contribution": round(sla_component * st.session_state.weights["sla_urgency"], 1)},
        {"Signal": "Resubmittal",   "Raw value": f"Cycle {example['review_cycle']}",    "Component (0-1)": round(resub_component, 2),      "Weight": st.session_state.weights["resubmittal"],   "Contribution": round(resub_component * st.session_state.weights["resubmittal"], 1)},
        {"Signal": "Dwelling units","Raw value": f"{example['dwelling_units']} units",  "Component (0-1)": round(du_component, 2),         "Weight": st.session_state.weights["dwelling_units"],"Contribution": round(du_component * st.session_state.weights["dwelling_units"], 1)},
        {"Signal": "Valuation",     "Raw value": f"${int(example['valuation_usd']):,}", "Component (0-1)": round(val_component, 2),        "Weight": st.session_state.weights["valuation"],     "Contribution": round(val_component * st.session_state.weights["valuation"], 1)},
        {"Signal": "Complexity",    "Raw value": f"{example['n_disciplines']} disc.",   "Component (0-1)": round(complexity_component, 2), "Weight": st.session_state.weights["complexity"],    "Contribution": round(complexity_component * st.session_state.weights["complexity"], 1)},
        {"Signal": "Staleness",     "Raw value": f"{example['days_since_activity']} idle days", "Component (0-1)": round(stale_component, 2), "Weight": st.session_state.weights["staleness"],     "Contribution": round(stale_component * st.session_state.weights["staleness"], 1)},
    ])

    st.dataframe(transparency, use_container_width=True, hide_index=True)
    st.info(f"**Final triage score:** {example['triage_score']} → **{example['priority_tier']}**")
