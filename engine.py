import os
import polars as pl
from typing import Dict, List, Tuple, Any, Optional

def load_data(file_path: str) -> pl.DataFrame:
    """Loads a CSV or Parquet file into a Polars DataFrame.
    Automatically attempts to parse date/time strings if possible.
    """
    ext = os.path.splitext(file_path)[1].lower()
    
    if ext == '.csv':
        # Try reading with automatic date parsing enabled
        try:
            return pl.read_csv(file_path, try_parse_dates=True)
        except Exception as e:
            # Fallback in case of parsing errors (e.g., encoding issues)
            try:
                return pl.read_csv(file_path, try_parse_dates=True, ignore_errors=True)
            except Exception:
                # Try reading as ISO-8859-1 encoding if UTF-8 fails
                return pl.read_csv(file_path, try_parse_dates=True, encoding="iso-8859-1")
    elif ext == '.parquet':
        return pl.read_parquet(file_path)
    else:
        raise ValueError(f"Unsupported file format: {ext}. Only CSV and Parquet are supported.")

def save_data(df: pl.DataFrame, file_path: str) -> None:
    """Saves a Polars DataFrame to a CSV or Parquet file."""
    ext = os.path.splitext(file_path)[1].lower()
    # Ensure directory exists
    dir_name = os.path.dirname(file_path)
    if dir_name:
        os.makedirs(dir_name, exist_ok=True)
        
    if ext == '.csv':
        df.write_csv(file_path)
    elif ext == '.parquet':
        df.write_parquet(file_path)
    else:
        raise ValueError(f"Unsupported file format: {ext}. Only CSV and Parquet are supported.")

def classify_column(series: pl.Series) -> str:
    """Classifies a column into: Temporal, Categorical, or Metric."""
    dtype = series.dtype
    
    # 1. Temporal
    if dtype in (pl.Date, pl.Datetime, pl.Time, pl.Duration):
        return "Temporal"
        
    # Check if string column contains date/time structures
    if dtype in (pl.String, pl.Utf8):
        # Sample non-null values
        sample = series.drop_nulls().head(100)
        if len(sample) > 0:
            try:
                # Try to parse string to datetime. If it successfully parses
                # a high fraction (>= 90%) of non-null values, classify as Temporal.
                parsed = sample.str.to_datetime(strict=False)
                parsed_nulls = parsed.null_count()
                if parsed_nulls / len(sample) <= 0.1:
                    return "Temporal"
            except Exception:
                pass
                
    # 2. Metric
    if dtype in (pl.Int8, pl.Int16, pl.Int32, pl.Int64,
                 pl.UInt8, pl.UInt16, pl.UInt32, pl.UInt64,
                 pl.Float32, pl.Float64):
        # We also need to check if it's a binary/flag or low cardinality integer
        # that might function as Categorical, but by default it's a Metric.
        return "Metric"
        
    # 3. Categorical (default fallback for strings, booleans, list/object types)
    return "Categorical"

def try_parse_temporal_columns(df: pl.DataFrame) -> pl.DataFrame:
    """Casts columns to Datetime if they are detected as temporal but currently stored as strings."""
    cols_to_cast = {}
    for col in df.columns:
        series = df[col]
        if series.dtype in (pl.String, pl.Utf8):
            if classify_column(series) == "Temporal":
                cols_to_cast[col] = pl.col(col).str.to_datetime(strict=False)
                
    if cols_to_cast:
        return df.with_columns(**cols_to_cast)
    return df

def get_unique_samples(series: pl.Series, limit: int = 100) -> List[Any]:
    """Returns up to `limit` unique non-null values from a Series."""
    unique_series = series.drop_nulls().unique()
    # Convert to python list and slice
    samples = unique_series.head(limit).to_list()
    # Sort samples for cleaner display
    try:
        samples = sorted(samples)
    except Exception:
        pass
    return samples

def profile_dataset(df: pl.DataFrame) -> Dict[str, Any]:
    """Generates detailed profile report of all columns in the dataset."""
    total_rows = len(df)
    profile = {
        "summary": {
            "total_rows": total_rows,
            "total_columns": len(df.columns),
            "size_bytes": df.estimated_size()
        },
        "columns": {}
    }
    
    # Auto-detect date/time string columns and cast them
    df = try_parse_temporal_columns(df)
    
    for col in df.columns:
        series = df[col]
        category = classify_column(series)
        null_count = series.null_count()
        null_pct = (null_count / total_rows * 100) if total_rows > 0 else 0
        unique_vals = get_unique_samples(series, limit=100)
        unique_count = series.n_unique()
        
        col_profile = {
            "name": col,
            "dtype": str(series.dtype),
            "category": category,
            "null_count": int(null_count),
            "null_percentage": float(null_pct),
            "unique_count": int(unique_count),
            "unique_samples": unique_vals[:5]  # first 5 for quick preview
        }
        
        if category == "Metric":
            try:
                col_profile.update({
                    "min": float(series.min()) if series.min() is not None else None,
                    "max": float(series.max()) if series.max() is not None else None,
                    "mean": float(series.mean()) if series.mean() is not None else None,
                    "median": float(series.median()) if series.median() is not None else None,
                    "std_dev": float(series.std()) if series.std() is not None else None
                })
            except Exception:
                col_profile.update({
                    "min": None, "max": None, "mean": None, "median": None, "std_dev": None
                })
        elif category == "Categorical" or category == "Temporal":
            # Compute top value counts (frequencies)
            try:
                # Value counts returns a df with col and 'count' (or 'counts')
                vc = series.value_counts(sort=True)
                top_vc = vc.head(5)
                # Parse to dict list
                col_name = vc.columns[0]
                freqs = []
                for row in top_vc.iter_rows(named=True):
                    val = row[col_name]
                    cnt = row["count"] if "count" in row else row["counts"]
                    pct = (cnt / total_rows * 100) if total_rows > 0 else 0
                    freqs.append({
                        "value": str(val) if val is not None else "Null",
                        "count": int(cnt),
                        "percentage": float(pct)
                    })
                col_profile["value_counts"] = freqs
            except Exception:
                col_profile["value_counts"] = []
                
        profile["columns"][col] = col_profile
        
    return {
        "dataframe": df,  # returns the parsed dataframe
        "profile": profile
    }

def clean_data(df: pl.DataFrame, 
               columns_to_drop: List[str] = None,
               drop_null_cols: List[str] = None,
               filters: List[Tuple[str, str, Any]] = None) -> pl.DataFrame:
    """Applies high-performance cleaning operations on the dataset.
    - columns_to_drop: List of columns to drop.
    - drop_null_cols: List of columns where rows with null values should be dropped.
    - filters: List of filters as (col_name, operator, value), where operator is '==' or '>' or '<' etc.
    """
    cleaned = df.clone()
    
    # 1. Drop columns
    if columns_to_drop:
        cleaned = cleaned.drop([c for c in columns_to_drop if c in cleaned.columns])
        
    # 2. Drop nulls
    if drop_null_cols:
        valid_cols = [c for c in drop_null_cols if c in cleaned.columns]
        if valid_cols:
            cleaned = cleaned.drop_nulls(subset=valid_cols)
            
    # 3. Apply filters
    if filters:
        for col, op, val in filters:
            if col not in cleaned.columns:
                continue
            if op == "==":
                cleaned = cleaned.filter(pl.col(col) == val)
            elif op == "!=":
                cleaned = cleaned.filter(pl.col(col) != val)
            elif op == ">":
                cleaned = cleaned.filter(pl.col(col) > val)
            elif op == "<":
                cleaned = cleaned.filter(pl.col(col) < val)
                
    return cleaned
