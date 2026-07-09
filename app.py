import os
import glob
import streamlit as st
import polars as pl
from datetime import datetime

# Import modules from the current directory
import engine
import charts

# Page Configuration
st.set_page_config(
    page_title="Offline Data Cleaner & Visualizer",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Inject custom CSS for premium high-contrast dark UI
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;500;600;700&display=swap');
    
    /* Global Styles */
    html, body, [class*="css"] {
        font-family: 'Outfit', sans-serif;
    }
    
    /* Premium visual aesthetic cards */
    .metric-card {
        background-color: #1e293b;
        border: 1px solid #334155;
        border-radius: 12px;
        padding: 1.2rem;
        margin: 0.5rem 0;
        box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1), 0 2px 4px -1px rgba(0, 0, 0, 0.06);
    }
    
    .metric-header {
        font-size: 0.85rem;
        color: #94a3b8;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.075em;
    }
    
    .metric-num {
        font-size: 1.8rem;
        color: #38bdf8;
        font-weight: 700;
        margin-top: 0.25rem;
    }
    
    .metric-sub {
        font-size: 0.75rem;
        color: #64748b;
        margin-top: 0.25rem;
    }
    
    /* Bordered section for profiling details */
    .profile-card {
        background-color: #0f172a;
        border: 1px solid #1e293b;
        border-radius: 10px;
        padding: 1.5rem;
        margin-bottom: 1.5rem;
    }
    
    /* Badges */
    .badge {
        display: inline-block;
        padding: 0.25em 0.6em;
        font-size: 75%;
        font-weight: 700;
        line-height: 1;
        text-align: center;
        white-space: nowrap;
        vertical-align: baseline;
        border-radius: 0.375rem;
        margin-right: 0.5rem;
    }
    
    .badge-metric {
        background-color: rgba(56, 189, 248, 0.15);
        color: #38bdf8;
        border: 1px solid rgba(56, 189, 248, 0.3);
    }
    
    .badge-categorical {
        background-color: rgba(168, 85, 247, 0.15);
        color: #c084fc;
        border: 1px solid rgba(168, 85, 247, 0.3);
    }
    
    .badge-temporal {
        background-color: rgba(34, 197, 94, 0.15);
        color: #4ade80;
        border: 1px solid rgba(34, 197, 94, 0.3);
    }
</style>
""", unsafe_allow_html=True)

# Helper function to format bytes into readable scale
def format_bytes(size_bytes: int) -> str:
    if size_bytes == 0:
        return "0 B"
    for unit in ['B', 'KB', 'MB', 'GB']:
        if size_bytes < 1024:
            return f"{size_bytes:.2f} {unit}"
        size_bytes /= 1024
    return f"{size_bytes:.2f} TB"

# Function to read and list local directory files
def scan_directory_for_files(dir_path: str) -> list:
    if not dir_path or not os.path.exists(dir_path) or not os.path.isdir(dir_path):
        return []
    
    files_list = []
    # Search for .csv and .parquet files
    for ext in ["*.csv", "*.parquet"]:
        pattern = os.path.join(dir_path, ext)
        for filepath in glob.glob(pattern):
            try:
                stat_info = os.stat(filepath)
                files_list.append({
                    "name": os.path.basename(filepath),
                    "path": filepath,
                    "size_bytes": stat_info.st_size,
                    "modified": datetime.fromtimestamp(stat_info.st_mtime)
                })
            except Exception:
                pass
                
    # Sort files by modified date descending
    files_list.sort(key=lambda x: x["modified"], reverse=True)
    return files_list

# Initialize Session State
if "raw_df" not in st.session_state:
    st.session_state.raw_df = None
if "active_df" not in st.session_state:
    st.session_state.active_df = None
if "profile_report" not in st.session_state:
    st.session_state.profile_report = None
if "file_name" not in st.session_state:
    st.session_state.file_name = None
if "custom_filters" not in st.session_state:
    st.session_state.custom_filters = []
if "local_dir_path" not in st.session_state:
    st.session_state.local_dir_path = ""

# Sidebar logic
st.sidebar.title("📁 Data Source Selection")
st.sidebar.markdown("Choose a dataset from local uploads or monitor a folder pathway.")

# 1. Drag and Drop file uploader
uploaded_file = st.sidebar.file_uploader("Upload local CSV or Parquet file", type=["csv", "parquet"])

# 2. Local Directory Pathway Monitor
st.sidebar.subheader("🔍 Local Folder Monitor")
local_dir_input = st.sidebar.text_input(
    "Physical Directory Path", 
    value=st.session_state.local_dir_path,
    placeholder="e.g. C:\\Users\\dell\\Downloads\\DATA_VIS"
)

# Button to trigger scan manually
scan_btn = st.sidebar.button("🔄 Scan Folder Now")

scanned_files = []
if local_dir_input:
    st.session_state.local_dir_path = local_dir_input
    scanned_files = scan_directory_for_files(local_dir_input)
    if scanned_files:
        st.sidebar.success(f"Found {len(scanned_files)} datasets.")
    else:
        st.sidebar.info("No CSV or Parquet files found in this directory.")

# Dropdown list of detected files from scan
selected_scanned_file = None
if scanned_files:
    file_options = {f"{f['name']} ({format_bytes(f['size_bytes'])})": f for f in scanned_files}
    selected_option = st.sidebar.selectbox("Select scanned file to load", options=["None"] + list(file_options.keys()))
    if selected_option != "None":
        selected_scanned_file = file_options[selected_option]

# Load action handler
def trigger_load(filepath: str, name: str):
    with st.spinner(f"Loading {name} using Polars..."):
        try:
            df = engine.load_data(filepath)
            # Profile dataset
            res = engine.profile_dataset(df)
            st.session_state.raw_df = res["dataframe"]
            st.session_state.active_df = res["dataframe"]
            st.session_state.profile_report = res["profile"]
            st.session_state.file_name = name
            st.session_state.custom_filters = []  # Clear previous filters
            st.sidebar.success("Successfully loaded dataset!")
        except Exception as e:
            st.sidebar.error(f"Error loading file: {str(e)}")

# Determine if we should trigger a load
if uploaded_file is not None:
    # Check if this file is different from the currently loaded one
    if st.session_state.file_name != uploaded_file.name:
        # Save temporary uploaded file bytes
        temp_dir = os.path.join(os.getcwd(), ".temp")
        os.makedirs(temp_dir, exist_ok=True)
        temp_path = os.path.join(temp_dir, uploaded_file.name)
        with open(temp_path, "wb") as f:
            f.write(uploaded_file.getbuffer())
        trigger_load(temp_path, uploaded_file.name)
elif selected_scanned_file is not None:
    if st.session_state.file_name != selected_scanned_file["name"]:
        trigger_load(selected_scanned_file["path"], selected_scanned_file["name"])

# Dashboard Header
st.title("⚡ Offline Data Cleaner & Visualizer MVP")
st.markdown("A local-first visual analytics tool powered by Polars, Plotly, and Streamlit.")

# If no file is loaded, show instructions
if st.session_state.active_df is None:
    st.info("👈 Please load a dataset using the sidebar to begin.")
    
    # Showcase standard visual assets/features using visual placeholder card
    st.markdown("""
    ### Key Features
    
    - **High Performance**: Instantly loads and profiles datasets with millions of rows using the multithreaded Polars engine.
    - **Interactive Profiling**: Automatically classifies columns into Metrics, Categorical, and Temporal datatypes.
    - **Local-First Visuals**: Custom Plotly templates that conform to light/dark themes.
    - **100% Offline Report Export**: Save visualizations as self-contained HTML files incorporating Javascript, ready for offline sharing.
    - **Data Cleansing**: Fast column pruning, null dropping, and expression-based filters.
    """)
    
    st.stop()

# Short info bar showing active file
st.caption(f"📁 Active Dataset: **{st.session_state.file_name}** | Original Shape: {st.session_state.raw_df.shape[0]} rows, {st.session_state.raw_df.shape[1]} columns")

# Setup main tabs
tab_profiling, tab_cleaning, tab_visuals, tab_export = st.tabs([
    "📊 Data Profiling & Preview", 
    "🧹 Clean & Filter", 
    "📈 Interactive Visuals", 
    "💾 Export Data"
])

# ================= TAB 1: DATA PROFILING =================
with tab_profiling:
    st.subheader("Dataset Metrics")
    
    # Compute basic stats
    total_rows = st.session_state.active_df.shape[0]
    total_cols = st.session_state.active_df.shape[1]
    est_size = format_bytes(st.session_state.active_df.estimated_size())
    
    col1, col2, col3 = st.columns(3)
    with col1:
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-header">Total Rows</div>
            <div class="metric-num">{total_rows:,}</div>
            <div class="metric-sub">Rows currently active</div>
        </div>
        """, unsafe_allow_html=True)
    with col2:
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-header">Total Columns</div>
            <div class="metric-num">{total_cols}</div>
            <div class="metric-sub">Feature columns</div>
        </div>
        """, unsafe_allow_html=True)
    with col3:
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-header">DataFrame Size</div>
            <div class="metric-num">{est_size}</div>
            <div class="metric-sub">Estimated memory usage</div>
        </div>
        """, unsafe_allow_html=True)
        
    st.subheader("Data Preview")
    # Show first 100 rows
    preview_df = st.session_state.active_df.head(100).to_pandas()
    st.dataframe(preview_df, use_container_width=True)
    
    st.subheader("Column Metadata & Summary Stats")
    
    # Dropdown to inspect details of specific columns
    selected_col_profile = st.selectbox("Inspect column properties:", options=st.session_state.active_df.columns)
    
    if selected_col_profile:
        col_prof = st.session_state.profile_report["columns"].get(selected_col_profile)
        if col_prof:
            # Color badge depending on category
            badge_class = "badge-metric" if col_prof['category'] == "Metric" else \
                          "badge-temporal" if col_prof['category'] == "Temporal" else "badge-categorical"
            
            st.markdown(f"""
            <div class="profile-card">
                <h3>{selected_col_profile} <span class="badge {badge_class}">{col_prof['category']}</span></h3>
                <p><b>Polars Datatype:</b> <code>{col_prof['dtype']}</code></p>
                <hr style="border: 0; border-top: 1px solid #1e293b; margin: 1rem 0;">
                <div style="display: flex; gap: 3rem;">
                    <div>
                        <p><b>Null Count:</b> {col_prof['null_count']:,}</p>
                        <p><b>Null Percentage:</b> {col_prof['null_percentage']:.2f}%</p>
                    </div>
                    <div>
                        <p><b>Unique Count:</b> {col_prof['unique_count']:,}</p>
                        <p><b>Sample Values:</b> <code>{col_prof['unique_samples']}</code></p>
                    </div>
                </div>
            </div>
            """, unsafe_allow_html=True)
            
            # Show specific statistics based on type
            if col_prof['category'] == "Metric":
                st.markdown("#### Statistical Summary")
                stats_data = {
                    "Statistic": ["Minimum", "Maximum", "Mean", "Median", "Standard Deviation"],
                    "Value": [
                        f"{col_prof['min']:,.4f}" if col_prof['min'] is not None else "N/A",
                        f"{col_prof['max']:,.4f}" if col_prof['max'] is not None else "N/A",
                        f"{col_prof['mean']:,.4f}" if col_prof['mean'] is not None else "N/A",
                        f"{col_prof['median']:,.4f}" if col_prof['median'] is not None else "N/A",
                        f"{col_prof['std_dev']:,.4f}" if col_prof['std_dev'] is not None else "N/A"
                    ]
                }
                st.table(stats_data)
            else:
                st.markdown("#### Value Distribution (Top 5)")
                vc_list = col_prof.get("value_counts", [])
                if vc_list:
                    vc_data = {
                        "Value": [item["value"] for item in vc_list],
                        "Count": [f"{item['count']:,}" for item in vc_list],
                        "Percentage": [f"{item['percentage']:.2f}%" for item in vc_list]
                    }
                    st.table(vc_data)
                else:
                    st.info("Value distribution is unavailable for this column.")

# ================= TAB 2: DATA CLEANING =================
with tab_cleaning:
    st.subheader("Data Cleaning Operations")
    
    col_clean_1, col_clean_2 = st.columns(2)
    
    with col_clean_1:
        st.markdown("#### Drop Columns")
        cols_to_drop = st.multiselect("Select columns to discard:", options=st.session_state.active_df.columns)
        
        st.markdown("#### Drop Null Rows")
        nulls_cols_to_check = st.multiselect("Select columns to scan for nulls (rows with nulls in these columns will be discarded):", options=st.session_state.active_df.columns)
        
    with col_clean_2:
        st.markdown("#### Add Filter Expressions")
        
        filter_col = st.selectbox("Select column to filter:", options=["None"] + st.session_state.active_df.columns)
        
        if filter_col != "None":
            # Select operator based on column type
            # Find column category
            col_category = st.session_state.profile_report["columns"][filter_col]["category"]
            
            operators = ["==", "!="]
            if col_category == "Metric" or col_category == "Temporal":
                operators.extend([">", "<", ">=", "<="])
            else:
                operators.append("contains")
                
            op = st.selectbox("Operator:", options=operators)
            
            filter_val = st.text_input("Filter Value:")
            
            if st.button("➕ Add Filter Expression"):
                # Handle numeric typing if Metric
                typed_val = filter_val
                if col_category == "Metric":
                    try:
                        typed_val = float(filter_val) if '.' in filter_val else int(filter_val)
                    except ValueError:
                        pass
                
                st.session_state.custom_filters.append((filter_col, op, typed_val))
                st.success(f"Added filter: `{filter_col} {op} {typed_val}`")
                
        # Display currently configured filters
        if st.session_state.custom_filters:
            st.markdown("**Currently Applied Filters:**")
            for i, f in enumerate(st.session_state.custom_filters):
                st.code(f"{f[0]} {f[1]} {f[2]}")
            if st.button("🗑️ Clear All Filters"):
                st.session_state.custom_filters = []
                st.rerun()

    st.markdown("---")
    
    # Execution panel
    st.subheader("Apply and Preview Cleaning")
    
    # Perform temporary cleaning pipeline to show preview
    temp_cleaned_df = st.session_state.active_df.clone()
    
    # 1. Drop columns
    if cols_to_drop:
        temp_cleaned_df = temp_cleaned_df.drop([c for c in cols_to_drop if c in temp_cleaned_df.columns])
        
    # 2. Drop nulls
    if nulls_cols_to_check:
        temp_cleaned_df = temp_cleaned_df.drop_nulls(subset=nulls_cols_to_check)
        
    # 3. Apply custom filters
    if st.session_state.custom_filters:
        for col, op, val in st.session_state.custom_filters:
            if col not in temp_cleaned_df.columns:
                continue
            try:
                if op == "==":
                    temp_cleaned_df = temp_cleaned_df.filter(pl.col(col) == val)
                elif op == "!=":
                    temp_cleaned_df = temp_cleaned_df.filter(pl.col(col) != val)
                elif op == ">":
                    temp_cleaned_df = temp_cleaned_df.filter(pl.col(col) > val)
                elif op == "<":
                    temp_cleaned_df = temp_cleaned_df.filter(pl.col(col) < val)
                elif op == ">=":
                    temp_cleaned_df = temp_cleaned_df.filter(pl.col(col) >= val)
                elif op == "<=":
                    temp_cleaned_df = temp_cleaned_df.filter(pl.col(col) <= val)
                elif op == "contains":
                    temp_cleaned_df = temp_cleaned_df.filter(pl.col(col).str.contains(str(val)))
            except Exception as e:
                st.error(f"Error applying filter `{col} {op} {val}`: {str(e)}")
                
    # Compare row counts
    diff_rows = st.session_state.active_df.shape[0] - temp_cleaned_df.shape[0]
    
    col_stat1, col_stat2 = st.columns(2)
    col_stat1.metric("Rows remaining", f"{temp_cleaned_df.shape[0]:,}", f"-{diff_rows:,}" if diff_rows > 0 else "0")
    col_stat2.metric("Columns remaining", f"{temp_cleaned_df.shape[1]}")
    
    # Update active dataframe in session state
    if st.button("💾 Apply Cleaned Data permanently to Session"):
        # Regenerate profiling report on the newly cleaned data
        res = engine.profile_dataset(temp_cleaned_df)
        st.session_state.active_df = res["dataframe"]
        st.session_state.profile_report = res["profile"]
        st.success("Successfully applied cleaned dataset! Metadata and profiling reports have been updated.")
        st.rerun()

# ================= TAB 3: VISUALIZATIONS =================
with tab_visuals:
    st.subheader("Interactive Visualizations")
    
    col_v1, col_v2 = st.columns([1, 3])
    
    with col_v1:
        st.markdown("#### Chart Axes Config")
        # Horizontal layout parameters
        x_col = st.selectbox("X Axis Column:", options=st.session_state.active_df.columns, index=0)
        y_index = 1 if len(st.session_state.active_df.columns) > 1 else 0
        y_col = st.selectbox("Y Axis Column:", options=st.session_state.active_df.columns, index=y_index)
        
        # Display settings
        st.markdown("#### Style & Scale Controls")
        custom_title = st.text_input("Chart Title", value="")
        custom_x_label = st.text_input("X Axis Label", value=x_col)
        custom_y_label = st.text_input("Y Axis Label", value=y_col)
        
        theme_toggle = st.selectbox("Color Theme Mode", options=["dark", "light"], index=0)
        
        x_log = st.checkbox("Log scale (X-Axis)", value=False)
        y_log = st.checkbox("Log scale (Y-Axis)", value=False)
        show_trend = st.checkbox("Show regression trendline (Scatter only)", value=True)
        
    with col_v2:
        if x_col == y_col:
            st.warning("⚠️ X and Y axes columns must be different. Please select distinct columns to visualize.")
        else:
            # Categorize selected columns
            x_cat = st.session_state.profile_report["columns"][x_col]["category"]
            y_cat = st.session_state.profile_report["columns"][y_col]["category"]
            
            fig = None
            chart_type = ""
            
            # Smart matching rules
            if x_cat == "Categorical" and y_cat == "Metric":
                chart_type = "Bar Chart"
                fig = charts.create_bar_chart(
                    st.session_state.active_df, x_col, y_col, 
                    theme_name=theme_toggle, y_log_scale=y_log, title=custom_title or None
                )
            elif x_cat == "Temporal" and y_cat == "Metric":
                chart_type = "Line Chart Timeline"
                fig = charts.create_line_chart(
                    st.session_state.active_df, x_col, y_col, 
                    theme_name=theme_toggle, y_log_scale=y_log, title=custom_title or None
                )
            elif x_cat == "Metric" and y_cat == "Metric":
                chart_type = "Scatter Plot"
                fig = charts.create_scatter_plot(
                    st.session_state.active_df, x_col, y_col, 
                    theme_name=theme_toggle, x_log_scale=x_log, y_log_scale=y_log,
                    show_trendline=show_trend, title=custom_title or None
                )
            else:
                # Fallback - plot a bar chart if X is Categorical, or standard scatter otherwise
                if x_cat == "Categorical":
                    chart_type = "Bar Chart (Fallback)"
                    fig = charts.create_bar_chart(
                        st.session_state.active_df, x_col, y_col, 
                        theme_name=theme_toggle, y_log_scale=y_log, title=custom_title or None
                    )
                else:
                    chart_type = "Scatter Plot (Fallback)"
                    fig = charts.create_scatter_plot(
                        st.session_state.active_df, x_col, y_col, 
                        theme_name=theme_toggle, x_log_scale=x_log, y_log_scale=y_log,
                        show_trendline=show_trend, title=custom_title or None
                    )
                    
            # Override titles and labels if custom values are provided
            if fig:
                if custom_title:
                    fig.update_layout(title_text=custom_title)
                if custom_x_label:
                    fig.update_xaxes(title_text=custom_x_label)
                if custom_y_label:
                    fig.update_yaxes(title_text=custom_y_label)
                    
                # Render chart
                st.caption(f"⚡ Autodetected visual matching: **{chart_type}** ({x_cat} vs {y_cat})")
                st.plotly_chart(fig, use_container_width=True)
                
                # Export offline HTML bytes
                import io
                import plotly.io as pio
                
                # Export offline HTML to bytes
                html_buffer = io.StringIO()
                pio.write_html(
                    fig, 
                    html_buffer, 
                    include_plotlyjs=True, 
                    full_html=True,
                    config={"responsive": True, "displaylogo": False}
                )
                html_bytes = html_buffer.getvalue().encode('utf-8')
                
                # Download interactive report button
                st.download_button(
                    label="📥 Download Standalone Interactive Report (Offline HTML)",
                    data=html_bytes,
                    file_name=f"report_{x_col}_vs_{y_col}.html",
                    mime="text/html"
                )
            else:
                st.warning("Unable to automatically match visualization for the selected columns.")

# ================= TAB 4: EXPORT DATA =================
with tab_export:
    st.subheader("Export Processed Data")
    
    st.markdown("You can download the cleaned dataset directly via the browser or save it to a physical shared directory on the local machine.")
    
    export_format = st.radio("Export File Format:", options=[".csv", ".parquet"], horizontal=True)
    
    # 1. Download bytes via browser
    if export_format == ".csv":
        data_bytes = st.session_state.active_df.write_csv().encode('utf-8')
        mime_type = "text/csv"
    else:
        # Parquet requires writing to a buffer
        import io
        buf = io.BytesIO()
        st.session_state.active_df.write_parquet(buf)
        data_bytes = buf.getvalue()
        mime_type = "application/octet-stream"
        
    st.download_button(
        label=f"📥 Download Cleaned Dataset ({export_format.upper()})",
        data=data_bytes,
        file_name=f"cleaned_dataset{export_format}",
        mime=mime_type
    )
    
    st.markdown("---")
    
    # 2. Save directly to a local path (completely offline shared folder)
    st.markdown("#### Save to Shared Local Folder")
    dest_folder = st.text_input("Destination Folder Path:", value=st.session_state.local_dir_path)
    dest_filename = st.text_input("Filename:", value=f"cleaned_{st.session_state.file_name or 'dataset'}")
    
    # Ensure correct extension
    if not dest_filename.endswith(export_format):
        # Strip any other extension first
        dest_filename = os.path.splitext(dest_filename)[0] + export_format
        
    if st.button("💾 Save Dataset to Local Path"):
        if not dest_folder:
            st.error("Please enter a valid destination folder path.")
        else:
            full_dest_path = os.path.join(dest_folder, dest_filename)
            try:
                engine.save_data(st.session_state.active_df, full_dest_path)
                st.success(f"Successfully saved cleaned dataset to: `{full_dest_path}`")
            except Exception as e:
                st.error(f"Error saving to destination: {str(e)}")
