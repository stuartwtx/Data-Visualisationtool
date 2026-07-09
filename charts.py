import plotly.graph_objects as go
import plotly.io as pio
import polars as pl
import numpy as np
from typing import Dict, Any, Optional, Tuple

# Premium Color Themes to match modern dashboard aesthetics
THEMES = {
    "dark": {
        "bg_color": "#0f172a",       # Slate 900
        "paper_color": "#1e293b",    # Slate 800
        "text_color": "#f8fafc",     # Slate 50
        "grid_color": "#334155",     # Slate 700
        "accent_color": "#38bdf8",   # Sky 400
        "line_color": "#38bdf8",
        "trend_color": "#f43f5e",    # Rose 500
        "colorscale": "Tealgrn"
    },
    "light": {
        "bg_color": "#f8fafc",      # Slate 50
        "paper_color": "#ffffff",   # White
        "text_color": "#0f172a",    # Slate 900
        "grid_color": "#e2e8f0",    # Slate 200
        "accent_color": "#0284c7",  # Sky 600
        "line_color": "#0284c7",
        "trend_color": "#ea580c",   # Orange 600
        "colorscale": "Plasma"
    }
}

def apply_layout_styles(fig: go.Figure, 
                        title: str, 
                        x_title: str, 
                        y_title: str, 
                        theme_name: str = "dark", 
                        y_log_scale: bool = False,
                        x_log_scale: bool = False) -> go.Figure:
    """Applies common visual parameters, font styles, grid lines, and sizing to ensure visual excellence."""
    theme = THEMES.get(theme_name, THEMES["dark"])
    
    fig.update_layout(
        title={
            'text': title,
            'y': 0.95,
            'x': 0.5,
            'xanchor': 'center',
            'yanchor': 'top',
            'font': {'size': 20, 'family': 'Inter, system-ui, sans-serif', 'color': theme["text_color"], 'weight': 'bold'}
        },
        font=dict(
            family="Inter, system-ui, sans-serif",
            size=12,
            color=theme["text_color"]
        ),
        paper_bgcolor=theme["paper_color"],
        plot_bgcolor=theme["bg_color"],
        xaxis=dict(
            title=dict(
                text=x_title,
                font=dict(size=14, color=theme["text_color"], weight='bold')
            ),
            tickfont=dict(color=theme["text_color"]),
            gridcolor=theme["grid_color"],
            zerolinecolor=theme["grid_color"],
            type="log" if x_log_scale else "linear"
        ),
        yaxis=dict(
            title=dict(
                text=y_title,
                font=dict(size=14, color=theme["text_color"], weight='bold')
            ),
            tickfont=dict(color=theme["text_color"]),
            gridcolor=theme["grid_color"],
            zerolinecolor=theme["grid_color"],
            type="log" if y_log_scale else "linear"
        ),
        margin=dict(l=60, r=40, t=80, b=60),
        legend=dict(
            bgcolor="rgba(0,0,0,0)",
            bordercolor="rgba(0,0,0,0)",
            font=dict(color=theme["text_color"])
        ),
        hovermode="closest",
        autosize=True
    )
    return fig

def create_bar_chart(df: pl.DataFrame, 
                     cat_col: str, 
                     metric_col: str, 
                     theme_name: str = "dark",
                     y_log_scale: bool = False,
                     title: Optional[str] = None) -> go.Figure:
    """Creates a premium bar chart mapping 1 Categorical column to 1 Metric column."""
    theme = THEMES.get(theme_name, THEMES["dark"])
    
    # Aggregate and sum/mean by categorical column
    agg_df = df.group_by(cat_col).agg(pl.col(metric_col).mean().alias(metric_col))
    # Drop nulls in categorical and metric
    agg_df = agg_df.drop_nulls()
    # Sort descending
    agg_df = agg_df.sort(metric_col, descending=True)
    
    # Cap cardinality at 25 for legibility
    total_categories = len(agg_df)
    if total_categories > 25:
        top_df = agg_df.head(25)
        # Combine the rest as "Other"
        other_sum = agg_df.slice(25).select(pl.col(metric_col).mean()).item()
        other_row = pl.DataFrame({cat_col: ["Other (Avg)"], metric_col: [other_sum]})
        agg_df = pl.concat([top_df, other_row])
        
    x_data = agg_df[cat_col].to_list()
    y_data = agg_df[metric_col].to_list()
    
    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=x_data,
        y=y_data,
        marker=dict(
            color=y_data,
            colorscale=theme["colorscale"],
            line=dict(color=theme["paper_color"], width=1)
        ),
        hovertemplate=f"<b>%{{x}}</b><br>{metric_col}: %{{y:,.2f}}<extra></extra>"
    ))
    
    default_title = f"Average {metric_col} by {cat_col}"
    if total_categories > 25:
        default_title += " (Top 25 + Average of Others)"
        
    fig = apply_layout_styles(
        fig, 
        title=title or default_title, 
        x_title=cat_col, 
        y_title=metric_col, 
        theme_name=theme_name,
        y_log_scale=y_log_scale
    )
    return fig

def create_line_chart(df: pl.DataFrame, 
                      temp_col: str, 
                      metric_col: str, 
                      theme_name: str = "dark",
                      y_log_scale: bool = False,
                      title: Optional[str] = None) -> go.Figure:
    """Creates a premium line chart mapping 1 Temporal column to 1 Metric column."""
    theme = THEMES.get(theme_name, THEMES["dark"])
    
    # Aggregate by date if multiple points exist per timestamp, sorting is required
    agg_df = df.group_by(temp_col).agg(pl.col(metric_col).mean().alias(metric_col))
    agg_df = agg_df.drop_nulls().sort(temp_col)
    
    x_data = agg_df[temp_col].to_list()
    y_data = agg_df[metric_col].to_list()
    
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=x_data,
        y=y_data,
        mode="lines+markers",
        line=dict(color=theme["line_color"], width=2.5),
        marker=dict(size=6, color=theme["line_color"]),
        hovertemplate=f"Date: %{{x}}<br>{metric_col}: %{{y:,.2f}}<extra></extra>"
    ))
    
    fig = apply_layout_styles(
        fig,
        title=title or f"{metric_col} Trend over {temp_col}",
        x_title=temp_col,
        y_title=metric_col,
        theme_name=theme_name,
        y_log_scale=y_log_scale
    )
    return fig

def create_scatter_plot(df: pl.DataFrame, 
                        metric_x: str, 
                        metric_y: str, 
                        theme_name: str = "dark",
                        x_log_scale: bool = False,
                        y_log_scale: bool = False,
                        show_trendline: bool = True,
                        title: Optional[str] = None) -> go.Figure:
    """Creates a premium scatter plot mapping 2 Metric columns, with an optional custom-calculated trendline."""
    theme = THEMES.get(theme_name, THEMES["dark"])
    
    # Drop rows with nulls in either of the columns
    if metric_x == metric_y:
        y_alias = f"{metric_y}_y_axis"
        subset_df = df.select([
            pl.col(metric_x),
            pl.col(metric_y).alias(y_alias)
        ]).drop_nulls()
        x_data = subset_df[metric_x].to_numpy()
        y_data = subset_df[y_alias].to_numpy()
    else:
        subset_df = df.select([metric_x, metric_y]).drop_nulls()
        x_data = subset_df[metric_x].to_numpy()
        y_data = subset_df[metric_y].to_numpy()
    
    fig = go.Figure()
    
    # Add Scatter markers
    fig.add_trace(go.Scatter(
        x=x_data,
        y=y_data,
        mode="markers",
        marker=dict(
            size=8,
            color=theme["accent_color"],
            opacity=0.7,
            line=dict(color=theme["paper_color"], width=0.5)
        ),
        name="Data Points",
        hovertemplate=f"{metric_x}: %{{x:,.2f}}<br>{metric_y}: %{{y:,.2f}}<extra></extra>"
    ))
    
    # Custom Numpy/Polars linear regression for trendline
    if show_trendline and len(x_data) > 1:
        try:
            x_mean = np.mean(x_data)
            y_mean = np.mean(y_data)
            numerator = np.sum((x_data - x_mean) * (y_data - y_mean))
            denominator = np.sum((x_data - x_mean) ** 2)
            
            if denominator != 0:
                slope = numerator / denominator
                intercept = y_mean - slope * x_mean
                
                # Get the min/max for drawing the line
                x_min, x_max = np.min(x_data), np.max(x_data)
                x_trend = np.array([x_min, x_max])
                y_trend = slope * x_trend + intercept
                
                equation = f"y = {slope:.4f}x + {intercept:.4f}"
                
                fig.add_trace(go.Scatter(
                    x=x_trend,
                    y=y_trend,
                    mode="lines",
                    line=dict(color=theme["trend_color"], width=2.5, dash="dash"),
                    name=f"Trend ({equation})",
                    hoverinfo="skip"
                ))
        except Exception:
            pass # Suppress regression errors if any matrix issues arise
            
    fig = apply_layout_styles(
        fig,
        title=title or f"{metric_y} vs {metric_x}",
        x_title=metric_x,
        y_title=metric_y,
        theme_name=theme_name,
        x_log_scale=x_log_scale,
        y_log_scale=y_log_scale
    )
    return fig

def export_chart_to_html(fig: go.Figure, file_path: str) -> None:
    """Exports a Plotly figure to a 100% offline-compatible HTML file by bundling plotly.js."""
    # Ensure directory exists
    import os
    dir_name = os.path.dirname(file_path)
    if dir_name:
        os.makedirs(dir_name, exist_ok=True)
        
    pio.write_html(
        fig, 
        file_path, 
        include_plotlyjs=True, 
        full_html=True,
        config={"responsive": True, "displaylogo": False}
    )
