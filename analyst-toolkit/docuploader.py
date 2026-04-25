import streamlit as st
import pandas as pd

# --- Page config ---
st.set_page_config(
    page_title="CSV Explorer",
    page_icon="🔍",
    layout="wide",
)

st.title("🔍 CSV / Excel Explorer")
st.caption("Upload a file, explore it, filter it, and download the result.")

# --- File uploader ---
uploaded_file = st.file_uploader(
    "Drop a CSV or Excel file here",
    type=["csv", "xlsx", "xls"],
    help="Max 200 MB by default. Your data stays in memory — nothing is saved to disk.",
)

# --- Early exit if no file ---
if uploaded_file is None:
    st.info("👆 Upload a file to get started.")
    st.stop()   # Nothing below runs until a file exists

# --- Cached loader: avoids re-reading the file on every rerun ---
@st.cache_data
def load_data(file):
    """Read the uploaded file into a DataFrame."""
    if file.name.endswith(".csv"):
        return pd.read_csv(file)
    else:
        return pd.read_excel(file)

try:
    df = load_data(uploaded_file)
except Exception as e:
    st.error(f"Couldn't read that file: {e}")
    st.stop()

# --- Top-line stats ---
col1, col2, col3, col4 = st.columns(4)
col1.metric("Rows", f"{len(df):,}")
col2.metric("Columns", len(df.columns))
col3.metric("Missing values", f"{df.isna().sum().sum():,}")
col4.metric("Memory", f"{df.memory_usage(deep=True).sum() / 1024:.1f} KB")

# --- Tabs: organized exploration ---
tab_preview, tab_schema, tab_filter, tab_stats = st.tabs(
    ["📋 Preview", "🏗️ Schema", "🎛️ Filter", "📊 Stats"]
)

with tab_preview:
    st.subheader("First 100 rows")
    st.dataframe(df.head(100), use_container_width=True, hide_index=True)

with tab_schema:
    st.subheader("Column types & null counts")
    schema_df = pd.DataFrame({
        "column": df.columns,
        "dtype": df.dtypes.astype(str).values,
        "non_null": df.notna().sum().values,
        "nulls": df.isna().sum().values,
        "unique": [df[c].nunique() for c in df.columns],
    })
    st.dataframe(schema_df, use_container_width=True, hide_index=True)

with tab_filter:
    st.subheader("Filter the data")
    st.caption("Pick a column and filter value(s). Filtered data is downloadable below.")

    filter_col = st.selectbox("Column to filter on", options=df.columns)

    # Different widget depending on column type
    if pd.api.types.is_numeric_dtype(df[filter_col]):
        min_v, max_v = float(df[filter_col].min()), float(df[filter_col].max())
        selected_range = st.slider(
            f"Range for {filter_col}",
            min_value=min_v, max_value=max_v,
            value=(min_v, max_v),
        )
        filtered = df[df[filter_col].between(*selected_range)]
    else:
        # Treat as categorical — multiselect
        unique_vals = df[filter_col].dropna().unique().tolist()
        # Cap at 200 options so we don't melt the browser
        if len(unique_vals) > 200:
            st.warning(f"{len(unique_vals)} unique values — showing first 200 only.")
            unique_vals = unique_vals[:200]
        selected = st.multiselect(
            f"Values of {filter_col}",
            options=unique_vals,
            default=unique_vals,
        )
        filtered = df[df[filter_col].isin(selected)]

    st.write(f"**{len(filtered):,}** rows match your filter.")
    st.dataframe(filtered.head(500), use_container_width=True, hide_index=True)

    # Download button — instant CSV export of the filtered slice
    st.download_button(
        "⬇️ Download filtered data (CSV)",
        data=filtered.to_csv(index=False).encode("utf-8"),
        file_name=f"filtered_{uploaded_file.name.rsplit('.', 1)[0]}.csv",
        mime="text/csv",
    )

with tab_stats:
    st.subheader("Numeric summary")
    numeric_df = df.select_dtypes(include="number")
    if numeric_df.empty:
        st.info("No numeric columns found.")
    else:
        st.dataframe(numeric_df.describe().T, use_container_width=True)

        st.subheader("Quick chart")
        num_col = st.selectbox("Pick a numeric column to chart", options=numeric_df.columns)
        chart_type = st.radio("Chart type", ["Histogram", "Line", "Bar (top 20)"], horizontal=True)

        if chart_type == "Histogram":
            st.bar_chart(numeric_df[num_col].value_counts().sort_index())
        elif chart_type == "Line":
            st.line_chart(numeric_df[num_col])
        else:
            st.bar_chart(numeric_df[num_col].nlargest(20))