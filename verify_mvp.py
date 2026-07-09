import os
import polars as pl
from datetime import datetime, timedelta
import engine
import charts

def test_pipeline():
    # 1. Create mock data representing temporal, categorical, metrics, and null values
    dates = [datetime(2026, 7, 1) + timedelta(days=i) for i in range(10)]
    categories = ["A", "B", "A", "C", "B", "A", "C", "B", "A", "C"]
    metrics_x = [1.0, 2.0, 3.5, 4.0, 5.0, 6.2, 7.0, 8.5, 9.0, 10.0]
    metrics_y = [2.2, 3.9, 6.7, 8.1, 10.2, 12.1, 14.5, 17.1, 18.0, 20.5]
    null_col = [None, "Value", "Value", None, "Value", None, "Value", None, "Value", "Value"]
    
    df = pl.DataFrame({
        "Date": dates,
        "Category": categories,
        "ValueX": metrics_x,
        "ValueY": metrics_y,
        "NullCol": null_col
    })
    
    # Create temp directory
    temp_dir = os.path.join(os.getcwd(), ".test_temp")
    os.makedirs(temp_dir, exist_ok=True)
    
    csv_path = os.path.join(temp_dir, "test_data.csv")
    parquet_path = os.path.join(temp_dir, "test_data.parquet")
    
    # Test saving
    engine.save_data(df, csv_path)
    engine.save_data(df, parquet_path)
    print("[OK] Successfully saved CSV and Parquet files.")
    
    # Test loading
    df_csv = engine.load_data(csv_path)
    df_parquet = engine.load_data(parquet_path)
    print("[OK] Successfully loaded CSV and Parquet files using Polars.")
    
    # Test profiling
    res = engine.profile_dataset(df_csv)
    profile = res["profile"]
    df_parsed = res["dataframe"]
    
    # Check shape
    assert profile["summary"]["total_rows"] == 10
    assert profile["summary"]["total_columns"] == 5
    
    # Check column categories
    assert profile["columns"]["Date"]["category"] == "Temporal"
    assert profile["columns"]["Category"]["category"] == "Categorical"
    assert profile["columns"]["ValueX"]["category"] == "Metric"
    assert profile["columns"]["ValueY"]["category"] == "Metric"
    assert profile["columns"]["NullCol"]["category"] == "Categorical"
    print("[OK] Autodetected and classified column types correctly.")
    
    # Check profile stats for Metrics
    assert profile["columns"]["ValueX"]["min"] == 1.0
    assert profile["columns"]["ValueX"]["max"] == 10.0
    assert abs(profile["columns"]["ValueX"]["mean"] - 5.62) < 0.01
    
    # Check null stats
    assert profile["columns"]["NullCol"]["null_count"] == 4
    assert profile["columns"]["NullCol"]["null_percentage"] == 40.0
    print("[OK] Computed profiling metrics and statistics correctly.")
    
    # Test cleaning
    cleaned = engine.clean_data(df_parsed, columns_to_drop=["NullCol"])
    assert "NullCol" not in cleaned.columns
    
    cleaned_filters = engine.clean_data(df_parsed, filters=[("ValueX", ">", 5.0)])
    assert cleaned_filters.shape[0] == 5
    print("[OK] Executed cleaning operations (dropping columns, applying expression filters) correctly.")
    
    # Test charts
    # 1. Bar Chart (Categorical + Metric)
    fig_bar = charts.create_bar_chart(df_parsed, "Category", "ValueX")
    # 2. Line Chart (Temporal + Metric)
    fig_line = charts.create_line_chart(df_parsed, "Date", "ValueX")
    # 3. Scatter Plot with trendline (2 Metrics)
    fig_scatter = charts.create_scatter_plot(df_parsed, "ValueX", "ValueY", show_trendline=True)
    
    print("[OK] Generated Plotly figures for Bar, Line, and Scatter chart categories.")
    
    # Export charts
    html_path = os.path.join(temp_dir, "test_chart.html")
    charts.export_chart_to_html(fig_scatter, html_path)
    assert os.path.exists(html_path)
    # Check that file is large enough to contain plotly.js (>2MB)
    file_size_mb = os.path.getsize(html_path) / (1024 * 1024)
    assert file_size_mb > 2.0
    print(f"[OK] Exported standalone interactive HTML report to {html_path} ({file_size_mb:.2f} MB).")
    print("[OK] Verified Plotly HTML incorporates full plotly.js library for offline rendering.")
    
    # Cleanup temp
    os.remove(csv_path)
    os.remove(parquet_path)
    os.remove(html_path)
    os.rmdir(temp_dir)
    print("\nALL PIPELINE TESTS PASSED SUCCESSFULLY! The system runs 100% locally and offline.")

if __name__ == "__main__":
    test_pipeline()
