from flask import Flask, render_template, request, jsonify
import pandas as pd
import numpy as np
import os
from preprocessing import clean_and_map, detect_and_handle_outliers
from scipy.stats import zscore
from visualisation import generate_chart
from config import GROQ_API_KEY
from flask import send_file


app = Flask(__name__)
UPLOAD_FOLDER = 'Uploads'
PROCESSED_FOLDER = 'processed'
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(PROCESSED_FOLDER, exist_ok=True)


uploaded_filename = None
uploaded_df = None
cleaned_df = None
detected_outliers = pd.DataFrame()
latest_processed_file = None

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/upload', methods=['POST'])
def upload_file():
    global uploaded_filename, uploaded_df
    file = request.files['file']
    if file:
        uploaded_filename = file.filename
        filepath = os.path.join(UPLOAD_FOLDER, uploaded_filename)
        file.save(filepath)
        try:
            uploaded_df = pd.read_csv(filepath)
            null_counts = uploaded_df.isnull().sum()
            total_nulls = null_counts.sum()
            null_summary = f"📋 Uploaded: <strong>{uploaded_filename}</strong> | 🧮 Total Null Values: <strong>{total_nulls}</strong>"
            null_table = "<table class='table-auto w-full border-collapse border border-gray-300'>"
            null_table += "<thead><tr><th class='border px-2 py-1'>Column</th><th class='border px-2 py-1'>Null Count</th></tr></thead><tbody>"
            for col, count in null_counts.items():
                null_table += f"<tr><td class='border px-2 py-1'>{col}</td><td class='border px-2 py-1'>{count}</td></tr>"
            null_table += "</tbody></table>"
            return render_template('index.html', null_summary=null_summary, null_table=null_table, show_preview_button=True, show_null_handling=True)
        except Exception as e:
            return render_template('index.html', null_summary=f"❌ Error reading file: {str(e)}", null_table=None)
    return render_template('index.html', null_summary="❌ No file uploaded.", null_table=None)

@app.route('/preview', methods=['POST'])
def preview_file():
    global uploaded_df, uploaded_filename
    print(uploaded_df.shape)
    if uploaded_df is None:
        return render_template('index.html', null_summary="❌ No file uploaded to preview.")
    try:
        rows, cols = uploaded_df.shape
        duplicate_count = uploaded_df.duplicated().sum()
        null_counts = uploaded_df.isnull().sum()
        total_nulls = null_counts.sum()

        
        preview_html = uploaded_df.to_html(classes="table-auto w-full border-collapse border border-gray-300", index=False)
        null_counts = uploaded_df.isnull().sum()
        total_nulls = null_counts.sum()
        null_summary = f"📋 Uploaded: <strong>{uploaded_filename}</strong> | 🧮 Total Null Values: <strong>{total_nulls}</strong>"
        null_table = "<table class='table-auto w-full border-collapse border border-gray-300'>"
        null_table += "<thead><tr><th class='border px-2 py-1'>Column</th><th class='border px-2 py-1'>Null Count</th></tr></thead><tbody>"
        for col, count in null_counts.items():
            null_table += f"<tr><td class='border px-2 py-1'>{col}</td><td class='border px-2 py-1'>{count}</td></tr>"
        null_table += "</tbody></table>"
        return render_template('index.html', preview_table=preview_html, null_summary=null_summary,  preview_rows=rows, preview_cols=cols, preview_duplicates=duplicate_count, preview_nulls=total_nulls, null_table=null_table, show_null_handling=True)
    except Exception as e:
        return render_template('index.html', null_summary=f"❌ Error generating preview: {str(e)}")



@app.route('/preprocess', methods=['POST'])
def preprocess_data():
    global cleaned_df, uploaded_filename, latest_processed_file, uploaded_df
    file = request.files.get('file')
    fill_strategy = request.form.get('fill_strategy')
    try:
        if file and file.filename:
            uploaded_filename = file.filename
            filepath = os.path.join(UPLOAD_FOLDER, file.filename)
            file.save(filepath)
            df = pd.read_csv(filepath)
            uploaded_df = df.copy()
        else:
            if uploaded_df is None:
                return render_template('index.html', table_data=None, logs=["No file available. Please upload first."])
            df = uploaded_df
        cleaned_df, cleaned_path, logs, imputed_cells = clean_and_map(df, uploaded_filename or 'data.csv', fill_strategy)
        latest_processed_file = os.path.basename(cleaned_path)
        headers = cleaned_df.columns.tolist()
        rows = []
        for idx in cleaned_df.index:
            row_cells = [f'<td class="bg-red-300 font-semibold">{cleaned_df.at[idx, col]}</td>' if (int(idx), col) in imputed_cells else f'<td>{cleaned_df.at[idx, col]}</td>' for col in headers]
            rows.append(f"<tr>{''.join(row_cells)}</tr>")
        table_html = f"""
        <table class="table-auto w-full border-collapse border border-gray-300">
            <thead><tr>{"".join([f"<th class='border px-2 py-1'>{col}</th>" for col in headers])}</tr></thead>
            <tbody>{"".join(rows)}</tbody>
        </table>
        """
        return render_template('index.html', table_data=table_html, logs=logs, show_download_button=True)
    except Exception as e:
        return render_template('index.html', table_data=None, logs=[f"Error preprocessing data: {str(e)}"]) 

@app.route("/detect_outliers", methods=["POST"])
def detect_outliers_step1():
    global cleaned_df, detected_outliers
    method = request.form.get("outlier_method")
    if cleaned_df is None:
        return render_template("index.html", outlier_logs=["Please preprocess the dataset first."])
    try:
        numeric_cols = ['Customer_Age', 'Order_Quantity', 'Unit_Cost ', 'Unit_Price ', 'Profit ', 'Cost ', 'Revenue']
        for col in numeric_cols:
            if col in cleaned_df.columns and cleaned_df[col].dtype == "object":
                cleaned_df[col] = cleaned_df[col].str.replace(r'[$, ]', '', regex=True).astype(float)
        numeric_cols = cleaned_df.select_dtypes(include=["int64", "float64"]).columns
        outlier_logs = []
        if method == "zscore":
            epsilon = 1e-8
            valid_cols = [col for col in numeric_cols if cleaned_df[col].std() > epsilon]
            if not valid_cols:
                outlier_logs.append("⚠ No valid numeric columns with variance found for Z-score detection.")
            else:
                z_scores = np.abs(zscore(cleaned_df[valid_cols]))
                detected_outliers = cleaned_df[(z_scores > 3).any(axis=1)]
                outlier_logs.append(f"📊 Detected {len(detected_outliers)} outliers using Z-score method on {len(valid_cols)} column(s).")
        elif method == "iqr":
            Q1 = cleaned_df[numeric_cols].quantile(0.25)
            Q3 = cleaned_df[numeric_cols].quantile(0.75)
            IQR = Q3 - Q1
            mask = ((cleaned_df[numeric_cols] < (Q1 - 1.5 * IQR)) | (cleaned_df[numeric_cols] > (Q3 + 1.5 * IQR)))
            detected_outliers = cleaned_df[mask.any(axis=1)]
            outlier_logs.append(f"📊 Detected {len(detected_outliers)} outliers using IQR method.")
        else:
            outlier_logs.append("❌ Invalid outlier detection method selected.")
        return render_template("index.html",
            outlier_logs=outlier_logs,
            outlier_table=detected_outliers.to_html(classes="table-auto highlight-outliers", index=False) if not detected_outliers.empty else None,
            show_handling_options=True)
    except Exception as e:
        return render_template("index.html", outlier_logs=[f"Error detecting outliers: {str(e)}"])

@app.route('/handle_outliers', methods=['POST'])
def handle_outliers_step2():
    global cleaned_df, detected_outliers, uploaded_filename, latest_processed_file
    action = request.form.get("outlier_action")
    if detected_outliers.empty:
        return render_template("index.html", outlier_logs=["No outliers were detected."])
    try:
        numeric_cols = cleaned_df.select_dtypes(include=["int64", "float64"]).columns
        outlier_logs = []
        if action == "remove":
            cleaned_df = cleaned_df.drop(detected_outliers.index)
            outlier_logs.append("✅ Removed detected outliers.")
        elif action == "transform":
            for col in numeric_cols:
                Q1 = cleaned_df[col].quantile(0.25)
                Q3 = cleaned_df[col].quantile(0.75)
                IQR = Q3 - Q1
                lower_bound = Q1 - 1.5 * IQR
                upper_bound = Q3 + 1.5 * IQR
                cleaned_df[col] = np.where(cleaned_df[col] < lower_bound, lower_bound,
                                    np.where(cleaned_df[col] > upper_bound, upper_bound, cleaned_df[col]))
            outlier_logs.append("🔁 Transformed outliers using IQR capping.")
        base_filename = os.path.splitext(uploaded_filename)[0]
        processed_path = os.path.join(PROCESSED_FOLDER, f"outlier_handled_{base_filename}.csv")
        cleaned_df.to_csv(processed_path, index=False)
        latest_processed_file = os.path.basename(processed_path)
        outlier_logs.append(f"💾 Saved updated dataset to {processed_path}")
        return render_template("index.html",
            outlier_logs=outlier_logs,
            post_outlier_table=cleaned_df.to_html(classes="table-auto cleaned-table", index=False),
            show_dtype_button=True,
            show_download_button=True)
    except Exception as e:
        return render_template("index.html", outlier_logs=[f"Error handling outliers: {str(e)}"])

@app.route('/show_dtypes', methods=['POST'])
def show_dtypes():
    global cleaned_df
    if cleaned_df is None:
        return render_template('index.html', logs=["No dataset available."])
    dtype_info = [f"{col}: {dtype}" for col, dtype in cleaned_df.dtypes.items()]
    return render_template("index.html", dtype_info=dtype_info, show_dtype_button=True)

# @app.route('/ask_conversion', methods=['POST'])
# def ask_conversion():
#     global cleaned_df
#     choice = request.form.get("conversion_choice")
#     if choice == "yes":
#         object_cols = cleaned_df.select_dtypes(include=["object"]).columns.tolist()
#         if not object_cols:
#             return render_template("index.html", dtype_logs=["No object columns available for conversion."], show_visual_button=True)
#         return render_template("index.html", show_dtype_form=True, dtype_columns=object_cols)
#     else:
#         return render_template("index.html", dtype_logs=["You chose not to convert. Proceed to visualization."], show_visual_button=True)

# @app.route("/convert_dtypes", methods=["POST"])
# def convert_dtypes():
#     global cleaned_df, uploaded_filename, latest_processed_file
#     selected_columns = request.form.getlist("convert_cols")
#     if not selected_columns:
#         return render_template("index.html", dtype_logs=["No columns selected for conversion."], show_visual_button=True)
#     try:
#         cleaned_df, logs, path = convert_object_columns_to_int(cleaned_df, selected_columns, uploaded_filename)
#         latest_processed_file = os.path.basename(path)
#         updated_dtype_info = "<table class='table-auto border-collapse border border-gray-400 w-full text-sm'><thead><tr><th class='border px-2 py-1'>Column</th><th class='border px-2 py-1'>Data Type</th></tr></thead><tbody>"
#         for col, dtype in cleaned_df.dtypes.items():
#             class_attr = ' class="bg-red-200 font-bold"' if col in selected_columns else ''
#             updated_dtype_info += f"<tr{class_attr}><td class='border px-2 py-1'>{col}</td><td class='border px-2 py-1'>{dtype}</td></tr>"
#         updated_dtype_info += "</tbody></table>"
#         return render_template("index.html",
#             dtype_logs=logs,
#             final_table=cleaned_df.to_html(classes="table-auto cleaned-table", index=False),
#             updated_dtype_info=updated_dtype_info,
#             show_visual_button=True,
#             show_download_button=True)
#     except Exception as e:
#         return render_template("index.html", dtype_logs=[f"Error converting dtypes: {str(e)}"])

@app.route("/get_columns_by_type", methods=["GET"])
def get_columns_by_type():
    global latest_processed_file
    # print(f"🔍 get_columns_by_type called with chart_type: {request.args.get('chart_type')}")
    if not latest_processed_file:
        processed_files = [f for f in os.listdir(PROCESSED_FOLDER) if f.endswith(".csv")]
        if not processed_files:
            print("❌ No processed files found")
            return jsonify({"success": False, "error": "No processed dataset available."})
        latest_processed_file = max(processed_files, key=lambda x: os.path.getctime(os.path.join(PROCESSED_FOLDER, x)))
    try:
        file_path = os.path.join(PROCESSED_FOLDER, latest_processed_file)
        df = pd.read_csv(file_path)
        numeric_cols = ['Customer_Age', 'Order_Quantity', 'Unit_Cost ', 'Unit_Price ', 'Profit ', 'Cost ', 'Revenue']
        for col in numeric_cols:
            if col in df.columns and df[col].dtype == "object":
                try:
                    df[col] = df[col].str.replace(r'[$, ]', '', regex=True).astype(float)
                except:
                    pass
        numeric_cols = df.select_dtypes(include=["int64", "float64"]).columns.tolist()
        categorical_cols = df.select_dtypes(include=["object", "category"]).columns.tolist()
        chart_type = request.args.get("chart_type", "bar")
        if chart_type in ["bar", "line"]:
            x_cols = categorical_cols or df.columns.tolist()
            y_cols = numeric_cols or df.columns.tolist()
        else:
            x_cols = categorical_cols or df.columns.tolist()
            y_cols = df.columns.tolist()
        print(f"X cols: {x_cols}, Y cols: {y_cols}")
        return jsonify({
            "success": True,
            "x_cols": x_cols,
            "y_cols": y_cols,
            "file_used": latest_processed_file
        })
    except Exception as e:
        print(f"❌ Error in get_columns_by_type: {str(e)}")
        return jsonify({"success": False, "error": f"Error reading dataset: {str(e)}"})
    
@app.route('/download', methods=['GET'])
def download_file():
    global uploaded_filename

    # First, check for the fully processed file (after conversion)
    converted_file = os.path.join("processed", f"converted_handled_{uploaded_filename}")

    # Fallback to outlier-handled file if conversion not done
    outlier_file = os.path.join("processed", f"outlier_handled_{uploaded_filename}")

    if os.path.exists(converted_file):
        return send_file(converted_file, as_attachment=True)
    elif os.path.exists(outlier_file):
        return send_file(outlier_file, as_attachment=True)
    else:
        return "No processed file found. Please preprocess the data first.", 404

# @app.route('/query', methods=['POST'])
# def ai_query():
#     try:
#         user_query = request.form.get('user_query', '').strip()
#         if not user_query:
#             return render_template("index.html", ai_response="Please provide a question about your dataset.")
#         global latest_processed_file
#         if not latest_processed_file:
#             processed_files = [f for f in os.listdir(PROCESSED_FOLDER) if f.endswith(".csv")]
#             if not processed_files:
#                 return render_template("index.html", ai_response="No processed dataset available. Please upload and process a dataset first.")
#             latest_processed_file = max(processed_files, key=lambda x: os.path.getctime(os.path.join(PROCESSED_FOLDER, x)))
#         file_path = os.path.join(PROCESSED_FOLDER, latest_processed_file)
#         df = pd.read_csv(file_path)
#         dataset_info = f"""
# Dataset: {latest_processed_file}
# Shape: {df.shape[0]} rows, {df.shape[1]} columns
# Columns: {', '.join(df.columns.tolist())}
# Data types: {dict(df.dtypes)}
# Numeric columns: {df.select_dtypes(include=['number']).columns.tolist()}
# Categorical columns: {df.select_dtypes(include=['object']).columns.tolist()}
# Missing values: {df.isnull().sum().sum()}
#         """
#         prompt = f"""
# You are a helpful data analyst assistant. You have access to a dataset with the following information:

# {dataset_info}

# User Question: {user_query}

# Provide a helpful, natural language response about the dataset. For visualization questions, suggest appropriate chart types and columns. Keep responses conversational and clear.
#         """
#         if not hasattr(app, 'groq_client') or app.groq_client is None:
#             try:
#                 from groq import Groq
#                 if GROQ_API_KEY:
#                     app.groq_client = Groq(api_key=GROQ_API_KEY)
#                 else:
#                     return render_template("index.html", ai_response="AI service not available - GROQ_API_KEY not found.")
#             except ImportError:
#                 return render_template("index.html", ai_response="AI service not available - Groq library not installed.")
#         response = app.groq_client.chat.completions.create(
#             model="llama-3.1-8b-instant",
#             messages=[{"role": "user", "content": prompt}],
#             temperature=0.7,
#             max_tokens=500
#         )
#         ai_response = response.choices[0].message.content.strip()
#         return render_template("index.html", ai_response=ai_response)
#     except Exception as e:
#         return render_template("index.html", ai_response=f"Error processing your question: {str(e)}")

@app.route('/query', methods=['POST'])
def ai_query():
    try:
        user_query = request.form.get('user_query', '').strip()
        if not user_query:
            return render_template("index.html", ai_response="Please provide a question about your dataset.")

        global latest_processed_file
        if not latest_processed_file:
            processed_files = [f for f in os.listdir(PROCESSED_FOLDER) if f.endswith(".csv")]
            if not processed_files:
                return render_template("index.html", ai_response="No processed dataset available. Please upload and process a dataset first.")
            latest_processed_file = max(processed_files, key=lambda x: os.path.getctime(os.path.join(PROCESSED_FOLDER, x)))

        file_path = os.path.join(PROCESSED_FOLDER, latest_processed_file)
        df = pd.read_csv(file_path)

        # --- Build richer dataset_info ---
        dataset_info = f"""
Dataset: {latest_processed_file}
Rows: {df.shape[0]} | Columns: {df.shape[1]}
Column types: {dict(df.dtypes.to_dict())}
Numeric columns: {df.select_dtypes(include=['number']).columns.tolist()}
Categorical columns: {df.select_dtypes(include=['object']).columns.tolist()}
Missing values (total): {df.isnull().sum().sum()}
First rows:
{df.head(5).to_string(index=False)}
        """

        prompt = f"""
You are a precise data analyst assistant. 
You have access to this dataset:

{dataset_info}

User Question: {user_query}

Guidelines:
- Trust the row count above. If rows > 0, never claim the dataset is empty. 
- Keep answers concise: 2–4 sentences max. 
- Mention only the most relevant stats or columns.
- For visualization questions: suggest 1–2 chart types and specific columns (X and Y).
- Do not speculate beyond the provided dataset.
- Give precise answers in natural english language and dont give code.
"""

        if not hasattr(app, 'groq_client') or app.groq_client is None:
            try:
                from groq import Groq
                if GROQ_API_KEY:
                    app.groq_client = Groq(api_key=GROQ_API_KEY)
                else:
                    return render_template("index.html", ai_response="AI service not available - GROQ_API_KEY not found.")
            except ImportError:
                return render_template("index.html", ai_response="AI service not available - Groq library not installed.")

        response = app.groq_client.chat.completions.create(
            model="llama-3.1-8b-instant",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3,  # lower = less rambling
            max_tokens=300
        )
        ai_response = response.choices[0].message.content.strip()
        return render_template("index.html", ai_response=ai_response)

    except Exception as e:
        return render_template("index.html", ai_response=f"Error processing your question: {str(e)}")

@app.route('/debug/files', methods=['GET'])
def debug_files():
    try:
        processed_files = os.listdir(PROCESSED_FOLDER)
        csv_files = [f for f in processed_files if f.endswith('.csv')]
        file_info = [{
            'name': f,
            'size': os.path.getsize(os.path.join(PROCESSED_FOLDER, f)),
            'modified': os.path.getmtime(os.path.join(PROCESSED_FOLDER, f)),
            'path': os.path.join(PROCESSED_FOLDER, f)
        } for f in csv_files]
        return jsonify({
            'success': True,
            'processed_folder': PROCESSED_FOLDER,
            'all_files': processed_files,
            'csv_files': file_info
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

@app.route('/visualize', methods=['POST'])
def visualize_chart():
    """legacy single-chart endpoint (kept for compatibility)"""
    global latest_processed_file
    try:
        if not latest_processed_file:
            processed_files = [f for f in os.listdir(PROCESSED_FOLDER) if f.endswith(".csv")]
            if not processed_files:
                return jsonify({"success": False, "error": "No processed dataset available for visualization."})
            latest_processed_file = max(processed_files, key=lambda x: os.path.getctime(os.path.join(PROCESSED_FOLDER, x)))
        chart_type = request.form.get("chart_type")
        x_col = request.form.get("x_col")
        y_col = request.form.get("y_col")
        color_col = request.form.get("color_col")
        if not x_col or not y_col:
            return jsonify({"success": False, "error": "Please select both X and Y axis columns."})
        chart_config, ai_text, error = generate_chart(latest_processed_file, chart_type, x_col, y_col, color_col)
        if error:
            return jsonify({"success": False, "error": error})
        return jsonify({
            "success": True,
            "chart_config": chart_config,
            "ai_text": ai_text,
            "message": "Chart data generated successfully!"
        })
    except Exception as e:
        return jsonify({"success": False, "error": f"Chart rendering failed: {str(e)}"})
    
@app.route('/visualize_multiple', methods=['POST'])
def visualize_multiple():
    """
    Accepts JSON body with {"charts": [ {chart_type, x_col, y_col, color_col}, ... ] }
    Returns: {"success": True, "charts": [ {success, config, ai_text, error}, ... ] }
    """
    global latest_processed_file
    try:
        payload = request.get_json(force=True)
        charts = payload.get("charts", [])
        if not isinstance(charts, list) or len(charts) == 0:
            return jsonify({"success": False, "error": "No charts provided."})

        # Ensure we have a processed file to use
        if not latest_processed_file:
            processed_files = [f for f in os.listdir(PROCESSED_FOLDER) if f.endswith(".csv")]
            if not processed_files:
                return jsonify({"success": False, "error": "No processed dataset available for visualization."})
            latest_processed_file = max(processed_files, key=lambda x: os.path.getctime(os.path.join(PROCESSED_FOLDER, x)))

        results = []
        for cfg in charts:
            chart_type = cfg.get("chart_type")
            x_col = cfg.get("x_col")
            y_col = cfg.get("y_col")
            color_col = cfg.get("color_col")
            chart_config, ai_text, error = generate_chart(latest_processed_file, chart_type, x_col, y_col, color_col)
            # generate_chart returns (json.dumps(config), ai_text, None) on success per your implementation
            results.append({
                "success": error is None,
                "config": chart_config,
                "ai_text": ai_text,
                "error": error
            })

        return jsonify({"success": True, "charts": results})
    except Exception as e:
        print(f"[visualize_multiple] Error: {e}")
        return jsonify({"success": False, "error": str(e)})
    

if __name__ == '__main__':
    app.run(debug=True)