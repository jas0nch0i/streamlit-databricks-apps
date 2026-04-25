import streamlit as st
import pandas as pd
from itertools import combinations

st.set_page_config(
    page_title="Multi-Sheet Joiner",
    page_icon="🔗",
    layout="wide",
)

st.title("🔗 Multi-Sheet Excel Joiner")
st.caption("Upload an Excel file with multiple sheets. The app will suggest join keys, let you merge them, then slice/pivot/chart the result.")

# ----------------------------------------------------------------------
# 1. FILE UPLOAD
# ----------------------------------------------------------------------
uploaded_file = st.file_uploader(
    "Drop an .xlsx file with multiple sheets",
    type=["xlsx", "xls"],
)

if uploaded_file is None:
    st.info("👆 Upload a file to begin.")
    st.stop()

@st.cache_data
def load_all_sheets(file):
    """Read every sheet into a dict of DataFrames."""
    xls = pd.ExcelFile(file)
    return {name: xls.parse(name) for name in xls.sheet_names}

try:
    sheets = load_all_sheets(uploaded_file)
except Exception as e:
    st.error(f"Couldn't read the file: {e}")
    st.stop()

st.success(f"Loaded **{len(sheets)}** sheets: {', '.join(sheets.keys())}")

# ----------------------------------------------------------------------
# 2. SHEET PREVIEW
# ----------------------------------------------------------------------
with st.expander("👀 Preview each sheet", expanded=False):
    for name, df in sheets.items():
        st.markdown(f"**{name}** — {len(df):,} rows × {len(df.columns)} cols")
        st.dataframe(df.head(5), use_container_width=True, hide_index=True)

# ----------------------------------------------------------------------
# 3. PICK THE FACT TABLE
# ----------------------------------------------------------------------
st.header("Step 1 — Pick your fact table")
st.caption("This is the main transaction/event table. Other sheets will be joined into it.")

# Heuristic: suggest the sheet with the most rows as the fact table
default_fact = max(sheets, key=lambda s: len(sheets[s]))
fact_name = st.selectbox(
    "Fact table",
    options=list(sheets.keys()),
    index=list(sheets.keys()).index(default_fact),
)
fact_df = sheets[fact_name]

# ----------------------------------------------------------------------
# 4. AUTO-DETECT JOIN KEYS
# ----------------------------------------------------------------------
st.header("Step 2 — Review suggested joins")
st.caption("The app looks at column names AND value overlap to suggest which columns to join on. Confidence = % of values in the smaller table that match the other table.")

def suggest_joins(sheets_dict, fact_sheet_name):
    """
    For every non-fact sheet, find columns that share a name with
    any already-joinable sheet (fact or lookup that chains off the fact).
    Returns list of dicts: {left_sheet, right_sheet, left_col, right_col, confidence}
    """
    suggestions = []
    fact_cols = set(sheets_dict[fact_sheet_name].columns)

    for other_name, other_df in sheets_dict.items():
        if other_name == fact_sheet_name:
            continue
        other_cols = set(other_df.columns)
        shared = fact_cols & other_cols
        for col in shared:
            left_vals = set(sheets_dict[fact_sheet_name][col].dropna().astype(str))
            right_vals = set(other_df[col].dropna().astype(str))
            if not left_vals or not right_vals:
                continue
            # Confidence = overlap as % of the smaller set
            overlap = len(left_vals & right_vals)
            smaller = min(len(left_vals), len(right_vals))
            confidence = overlap / smaller if smaller else 0
            suggestions.append({
                "left_sheet": fact_sheet_name,
                "right_sheet": other_name,
                "left_col": col,
                "right_col": col,
                "confidence": round(confidence, 2),
                "overlap_rows": overlap,
            })
    # Sort best first
    return sorted(suggestions, key=lambda x: x["confidence"], reverse=True)

suggestions = suggest_joins(sheets, fact_name)

if not suggestions:
    st.warning("⚠️ No matching column names found between sheets. You'll need to rename columns in Excel or upload a file where lookup keys share column names with the fact table.")
    st.stop()

# Show suggestions as a table
sug_df = pd.DataFrame(suggestions)
st.dataframe(sug_df, use_container_width=True, hide_index=True)

# Let user pick which joins to use
st.subheader("Select joins to apply")
st.caption("High confidence (≥ 0.8) usually means a true key. Low confidence may still be valid — review before applying.")

selected_joins = []
for i, s in enumerate(suggestions):
    default = s["confidence"] >= 0.5
    label = f"**{s['right_sheet']}** on `{s['left_col']}` (confidence: {s['confidence']:.0%}, {s['overlap_rows']:,} matching values)"
    if st.checkbox(label, value=default, key=f"join_{i}"):
        selected_joins.append(s)

# ----------------------------------------------------------------------
# 5. BUILD THE MERGED DATAFRAME
# ----------------------------------------------------------------------
st.header("Step 3 — Merged result")

if not selected_joins:
    st.info("Pick at least one join above to see the merged result.")
    st.stop()

@st.cache_data
def build_merged(fact_df, sheets_dict, joins):
    """Left-join each selected lookup into the fact table."""
    result = fact_df.copy()
    joined_sheets = []
    for j in joins:
        right = sheets_dict[j["right_sheet"]]
        # Suffix any duplicate non-key columns so we don't collide
        result = result.merge(
            right,
            how="left",
            left_on=j["left_col"],
            right_on=j["right_col"],
            suffixes=("", f"_{j['right_sheet']}"),
        )
        joined_sheets.append(j["right_sheet"])
    return result, joined_sheets

merged_df, joined_list = build_merged(fact_df, sheets, selected_joins)

col1, col2, col3 = st.columns(3)
col1.metric("Rows after join", f"{len(merged_df):,}")
col2.metric("Columns after join", len(merged_df.columns))
col3.metric("Sheets joined", len(joined_list))

# Sanity check: did join inflate the row count?
if len(merged_df) > len(fact_df):
    st.warning(
        f"⚠️ Row count went from {len(fact_df):,} to {len(merged_df):,}. "
        "This means a lookup table had duplicate keys — check your dimension tables."
    )

# ----------------------------------------------------------------------
# 6. EXPLORE / FILTER / CHART
# ----------------------------------------------------------------------
tab_preview, tab_filter, tab_pivot, tab_chart, tab_export = st.tabs(
    ["📋 Preview", "🎛️ Filter", "🔢 Pivot", "📊 Chart", "⬇️ Export"]
)

with tab_preview:
    st.dataframe(merged_df.head(200), use_container_width=True, hide_index=True)

with tab_filter:
    st.caption("Pick a column to filter by. Filter state carries into Pivot/Chart/Export tabs.")
    filter_col = st.selectbox("Filter column", options=merged_df.columns, key="filter_col")
    if pd.api.types.is_numeric_dtype(merged_df[filter_col]):
        lo, hi = float(merged_df[filter_col].min()), float(merged_df[filter_col].max())
        rng = st.slider("Range", min_value=lo, max_value=hi, value=(lo, hi))
        filtered = merged_df[merged_df[filter_col].between(*rng)]
    else:
        options = merged_df[filter_col].dropna().astype(str).unique().tolist()[:500]
        selected = st.multiselect("Values", options=options, default=options)
        filtered = merged_df[merged_df[filter_col].astype(str).isin(selected)]
    st.write(f"**{len(filtered):,}** rows after filter.")
    st.dataframe(filtered.head(500), use_container_width=True, hide_index=True)
    # Save filtered df in session state so other tabs can use it
    st.session_state["filtered_df"] = filtered

with tab_pivot:
    source = st.session_state.get("filtered_df", merged_df)
    st.caption(f"Pivoting {len(source):,} rows (filtered set).")
    numeric_cols = source.select_dtypes(include="number").columns.tolist()
    all_cols = source.columns.tolist()

    if not numeric_cols:
        st.info("No numeric columns to aggregate.")
    else:
        rows = st.multiselect("Rows", options=all_cols, max_selections=3)
        cols = st.selectbox("Columns (optional)", options=["(none)"] + all_cols)
        value = st.selectbox("Value", options=numeric_cols)
        agg = st.selectbox("Aggregation", ["sum", "mean", "count", "min", "max"])
        if rows:
            try:
                pivot_kwargs = dict(index=rows, values=value, aggfunc=agg)
                if cols != "(none)":
                    pivot_kwargs["columns"] = cols
                pivot = pd.pivot_table(source, **pivot_kwargs).fillna(0)
                st.dataframe(pivot, use_container_width=True)
            except Exception as e:
                st.error(f"Pivot failed: {e}")
        else:
            st.info("Pick at least one row dimension.")

with tab_chart:
    source = st.session_state.get("filtered_df", merged_df)
    numeric_cols = source.select_dtypes(include="number").columns.tolist()
    if not numeric_cols:
        st.info("No numeric columns to chart.")
    else:
        chart_type = st.radio("Chart type", ["Bar", "Line", "Area"], horizontal=True)
        group_by = st.selectbox("Group by", options=source.columns)
        value = st.selectbox("Metric", options=numeric_cols, key="chart_val")
        agg = st.selectbox("Aggregation", ["sum", "mean", "count"], key="chart_agg")
        grouped = source.groupby(group_by)[value].agg(agg).sort_values(ascending=False).head(25)
        if chart_type == "Bar":
            st.bar_chart(grouped)
        elif chart_type == "Line":
            st.line_chart(grouped)
        else:
            st.area_chart(grouped)

with tab_export:
    source = st.session_state.get("filtered_df", merged_df)
    st.write(f"Ready to export **{len(source):,}** rows × **{len(source.columns)}** columns.")
    st.download_button(
        "⬇️ Download merged data (CSV)",
        data=source.to_csv(index=False).encode("utf-8"),
        file_name=f"merged_{uploaded_file.name.rsplit('.', 1)[0]}.csv",
        mime="text/csv",
    )