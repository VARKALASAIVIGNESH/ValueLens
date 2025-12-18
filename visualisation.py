import os
import pandas as pd
import json
from dotenv import load_dotenv
from groq import Groq

load_dotenv()
api_key = os.getenv("GROQ_API_KEY")

if not api_key:
    print("Warning: GROQ_API_KEY not found in environment variables")

client = Groq(api_key=api_key) if api_key else None

def generate_chart(filename, chart_type, x_col, y_col=None, color_col=None, user_dir=''):
    processed_dir = os.path.join(user_dir, "processed") if user_dir else "processed"
    filepath = os.path.join(processed_dir, filename)
    if not os.path.exists(filepath):
        return None, f"❌ File not found: {filename}", None

    try:
        df = pd.read_csv(filepath)
        print(f"Dataset loaded: {filename}, shape: {df.shape}")
        print(f"Columns: {list(df.columns)}")
        print(f"Data types: {dict(df.dtypes)}")
        print(f"Sample data:\n{df.head().to_string()}")
    except Exception as e:
        return None, f"❌ Failed to read dataset: {str(e)}", None

    # Clean numeric columns with string formatting
    potential_numeric_cols = ['Customer_Age', 'Order_Quantity', 'Unit_Cost', 'Unit_Price', 'Profit', 'Cost', 'Revenue']
    for col in potential_numeric_cols:
        if col in df.columns and df[col].dtype == "object":
            try:
                df[col] = df[col].str.replace(r'[$, ]', '', regex=True).astype(float)
                print(f"Converted {col} to numeric")
            except Exception as e:
                print(f"Warning: Failed to convert {col} to numeric: {str(e)}")

    # Handle missing values
    for col in df.columns:
        if df[col].dtype == "object":
            df[col] = df[col].fillna("Unknown")
        else:
            df[col] = df[col].fillna(0)

    # Validate columns
    if x_col not in df.columns:
        return None, f"❌ X column '{x_col}' not found in dataset", None
    if y_col and y_col not in df.columns:
        return None, f"❌ Y column '{y_col}' not found in dataset", None

    # Validate chart type
    if chart_type not in ["bar", "line", "pie"]:
        return None, f"❌ Unsupported chart type: {chart_type}", None

    # Determine aggregation method
    is_numeric_y = y_col and df[y_col].dtype in ["int64", "float64"]
    ai_text = f"Generated {chart_type} chart"
    if chart_type in ["bar", "line"] and y_col and not is_numeric_y:
        print(f"Warning: Y column '{y_col}' is non-numeric ({df[y_col].dtype}), using count aggregation")
        ai_text += f" (Count of '{y_col}' occurrences for each '{x_col}')"
    elif chart_type in ["bar", "line"] and y_col:
        ai_text += f" (Mean of '{y_col}' for each '{x_col}')"
    elif chart_type == "pie" and y_col:
        ai_text += f" ({'Sum' if is_numeric_y else 'Count'} of '{y_col}' for each '{x_col}')"

    # Generate labels (unique non-null values)
    labels = df[x_col].astype(str).dropna().unique().tolist()
    print(f"Labels generated: {labels}")
    if not labels:
        return None, f"❌ No valid labels for X column '{x_col}'", None

    # Prepare datasets
    datasets = []
    color_map = {
        "blue": "rgba(52, 152, 219, 0.7)",      # Professional Blue
        "purple": "rgba(155, 89, 182, 0.7)",    # Purple
        "green": "rgba(46, 204, 113, 0.7)",     # Green
        "orange": "rgba(230, 126, 34, 0.7)",    # Orange
        "red": "rgba(231, 76, 60, 0.7)",        # Red
        "teal": "rgba(26, 188, 156, 0.7)",      # Teal
        "yellow": "rgba(241, 196, 15, 0.7)",    # Yellow
        "pink": "rgba(233, 30, 99, 0.7)",       # Pink
        "indigo": "rgba(63, 81, 181, 0.7)",     # Indigo
        "cyan": "rgba(0, 188, 212, 0.7)"        # Cyan
    }
    bg_color = color_map.get(color_col, "rgba(52, 152, 219, 0.7)")
    border_color = bg_color.replace("0.7", "1")

    if chart_type == "pie":
        if not y_col:
            return None, "❌ Pie chart requires a values column", None
        if is_numeric_y:
            values = df.groupby(x_col)[y_col].sum().reindex(labels).fillna(0).tolist()
        else:
            values = df.groupby(x_col)[y_col].count().reindex(labels).fillna(0).tolist()
        datasets.append({
            "data": values,
            "backgroundColor": [color_map[c] for c in color_map][:len(labels)]
        })
    else:
        if not y_col:
            return None, f"❌ {chart_type.capitalize()} chart requires a y-axis column", None
        if is_numeric_y:
            values = df.groupby(x_col)[y_col].mean().reindex(labels).fillna(0).tolist()
        else:
            values = df.groupby(x_col)[y_col].count().reindex(labels).fillna(0).tolist()
        datasets.append({
            "label": y_col,
            "data": values,
            "backgroundColor": bg_color,
            "borderColor": border_color,
            "borderWidth": 1
        })

    print(f"Values generated: {values}")
    if not values or all(v == 0 for v in values):
        return None, f"❌ No valid data for {chart_type} chart: check if '{y_col}' and '{x_col}' have compatible data", None

    chart_config = {
        "type": chart_type,
        "data": {
            "labels": labels,
            "datasets": datasets
        },
        "options": {
            "scales": {
                "y": {"beginAtZero": True} if chart_type in ["bar", "line"] else {}
            },
            "plugins": {
                "title": {
                    "display": True,
                    "text": f"{chart_type.capitalize()} Chart: {y_col or ''} vs {x_col}"
                }
            }
        }
    }

    return json.dumps(chart_config), ai_text, None