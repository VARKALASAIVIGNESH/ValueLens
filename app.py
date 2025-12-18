from flask import Flask, render_template, request, jsonify, session, redirect, url_for, send_file
import pandas as pd
import numpy as np
import os
from scipy.stats import zscore
from preprocessing import clean_and_map
from visualisation import generate_chart
from ai_handler import get_ai_response, get_ai_model_info
from auth import (create_user, authenticate_user, login_required, get_user_dir,
                  save_dashboard, get_user_dashboards, get_dashboard_by_token,
                  delete_dashboard, update_dashboard_public_status,
                  log_upload, log_query, get_user_activity, get_user_stats,
                  verify_otp, resend_otp)
import secrets

app = Flask(__name__)
app.secret_key = secrets.token_hex(32)

# Global folder
os.makedirs('user_data', exist_ok=True)


@app.route('/')
def landing():
    """Landing page"""
    if 'user' in session:
        return redirect(url_for('index'))
    return render_template('landing.html')


@app.route('/signup', methods=['GET', 'POST'])
def signup():
    """User registration"""
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        
        success, message = create_user(username, email, password)
        if success:
            # Redirect to OTP verification
            return redirect(url_for('verify_email', username=username))
        else:
            return render_template('signup.html', error=message)
    
    return render_template('signup.html')


@app.route('/verify-email')
def verify_email():
    """OTP verification page"""
    username = request.args.get('username')
    if not username:
        return redirect(url_for('signup'))
    return render_template('verify_otp.html', username=username)


@app.route('/verify-otp', methods=['POST'])
def verify_otp_route():
    """Verify OTP code"""
    username = request.form.get('username')
    otp_code = request.form.get('otp_code')
    
    success, message = verify_otp(username, otp_code)
    
    if success:
        return render_template('login.html', success=message)
    else:
        return render_template('verify_otp.html', username=username, error=message)


@app.route('/resend-otp', methods=['POST'])
def resend_otp_route():
    """Resend OTP"""
    username = request.form.get('username')
    success, message = resend_otp(username)
    
    if success:
        return render_template('verify_otp.html', username=username, success=message)
    else:
        return render_template('verify_otp.html', username=username, error=message)


@app.route('/login', methods=['GET', 'POST'])
def login():
    """User login"""
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        success, user = authenticate_user(username, password)
        if success:
            session['user'] = username
            return redirect(url_for('index'))
        else:
            return render_template('login.html', error="Invalid credentials or email not verified. Please check your email for OTP.")
    
    return render_template('login.html')


@app.route('/logout')
def logout():
    """User logout"""
    session.pop('user', None)
    return redirect(url_for('login'))


@app.route('/dashboard')
@login_required
def index():
    """Main dashboard"""
    username = session.get('user')
    
    # Load user's saved dashboards from database
    from auth import dashboards_collection
    saved_dashboards = list(dashboards_collection.find({"user_id": username}))
    
    # Get the most recent dashboard's charts if exists
    recent_charts = []
    if saved_dashboards:
        # Sort by created_at and get most recent
        saved_dashboards.sort(key=lambda x: x.get('created_at'), reverse=True)
        recent_charts = saved_dashboards[0].get('charts', [])
    
    return render_template('index.html', 
                         username=username,
                         saved_dashboards=saved_dashboards,
                         recent_charts=recent_charts)


@app.route('/upload', methods=['POST'])
@login_required
def upload_file():
    """Upload CSV file"""
    username = session.get('user')
    user_dir = get_user_dir(username)
    upload_folder = os.path.join(user_dir, 'uploads')
    
    file = request.files['file']
    if file:
        filename = file.filename
        filepath = os.path.join(upload_folder, filename)
        file.save(filepath)
        
        try:
            df = pd.read_csv(filepath)
            
            # Store file info in session
            session['current_file'] = filename
            session['file_path'] = filepath
            
            # Preview data
            preview_data = {
                'rows': len(df),
                'cols': len(df.columns),
                'duplicates': df.duplicated().sum(),
                'nulls': df.isnull().sum().sum()
            }
            
            # Log upload activity
            log_upload(username, filename, len(df), len(df.columns))
            
            preview_table = df.head(10).to_html(classes="data-table", index=False)
            
            return render_template('index.html', 
                                 username=username,
                                 preview_table=preview_table,
                                 preview_data=preview_data,
                                 show_null_handling=True)
        except Exception as e:
            return render_template('index.html', username=username, error=f"Error reading file: {str(e)}")
    
    return render_template('index.html', username=username, error="No file uploaded")


@app.route('/preprocess', methods=['POST'])
@login_required
def preprocess_data():
    """Preprocess uploaded data"""
    username = session.get('user')
    user_dir = get_user_dir(username)
    
    filepath = session.get('file_path')
    if not filepath or not os.path.exists(filepath):
        return render_template('index.html', username=username, error="No file uploaded. Please upload a file first.")
    
    fill_strategy = request.form.get('fill_strategy', 'drop')
    
    try:
        df = pd.read_csv(filepath)
        filename = session.get('current_file')
        
        cleaned_df, cleaned_path, logs, imputed_cells = clean_and_map(df, filename, fill_strategy, user_dir)
        
        # Store processed file in session
        session['processed_file'] = os.path.basename(cleaned_path)
        session['processed_path'] = cleaned_path
        session['processed_ready'] = True  # Flag for download button
        
        # Get rows to display from form
        rows_display = request.form.get('rows_display', '100')
        
        # Determine how many rows to show
        if rows_display == 'all':
            display_limit = len(cleaned_df)
        else:
            display_limit = min(int(rows_display), len(cleaned_df))
        
        # Create table HTML with highlighted imputed cells
        headers = cleaned_df.columns.tolist()
        rows_html = []
        for idx in cleaned_df.index[:display_limit]:
            row_cells = []
            for col in headers:
                if (int(idx), col) in imputed_cells:
                    row_cells.append(f'<td class="imputed-cell">{cleaned_df.at[idx, col]}</td>')
                else:
                    row_cells.append(f'<td>{cleaned_df.at[idx, col]}</td>')
            rows_html.append(f"<tr>{''.join(row_cells)}</tr>")
        
        table_html = f"""
        <table class="data-table">
            <thead><tr>{"".join([f"<th>{col}</th>" for col in headers])}</tr></thead>
            <tbody>{"".join(rows_html)}</tbody>
        </table>
        """
        
        return render_template('index.html',
                             username=username,
                             table_data=table_html,
                             logs=logs,
                             show_outlier_section=True)
    except Exception as e:
        return render_template('index.html', username=username, error=f"Preprocessing failed: {str(e)}")


@app.route('/detect_outliers', methods=['POST'])
@login_required
def detect_outliers_route():
    """Detect outliers in processed data"""
    username = session.get('user')
    processed_path = session.get('processed_path')
    
    if not processed_path or not os.path.exists(processed_path):
        return render_template('index.html', username=username, error="Please preprocess data first")
    
    method = request.form.get('outlier_method', 'zscore')
    
    try:
        df = pd.read_csv(processed_path)
        
        # Convert object columns that look numeric
        numeric_cols = ['Customer_Age', 'Order_Quantity', 'Unit_Cost ', 'Unit_Price ', 'Profit ', 'Cost ', 'Revenue']
        for col in numeric_cols:
            if col in df.columns and df[col].dtype == "object":
                df[col] = df[col].str.replace(r'[$, ]', '', regex=True).astype(float)
        
        numeric_cols = df.select_dtypes(include=["int64", "float64"]).columns
        outlier_logs = []
        detected_outliers = pd.DataFrame()
        
        if method == "zscore":
            epsilon = 1e-8
            valid_cols = [col for col in numeric_cols if df[col].std() > epsilon]
            if valid_cols:
                z_scores = np.abs(zscore(df[valid_cols]))
                detected_outliers = df[(z_scores > 3).any(axis=1)]
                outlier_logs.append(f"📊 Detected {len(detected_outliers)} outliers using Z-score method")
            else:
                outlier_logs.append("⚠ No valid numeric columns found")
        elif method == "iqr":
            Q1 = df[numeric_cols].quantile(0.25)
            Q3 = df[numeric_cols].quantile(0.75)
            IQR = Q3 - Q1
            mask = ((df[numeric_cols] < (Q1 - 1.5 * IQR)) | (df[numeric_cols] > (Q3 + 1.5 * IQR)))
            detected_outliers = df[mask.any(axis=1)]
            outlier_logs.append(f"📊 Detected {len(detected_outliers)} outliers using IQR method")
        
        # Store outliers in session
        session['has_outliers'] = len(detected_outliers) > 0
        session['outlier_count'] = len(detected_outliers)
        
        # Save outliers to file if found
        if len(detected_outliers) > 0:
            username = session.get('user')
            user_dir = get_user_dir(username)
            outlier_path = os.path.join(user_dir, 'outliers.csv')
            detected_outliers.to_csv(outlier_path, index=False)
            session['outliers_ready'] = True
        
        # Get rows to display from form
        rows_display = request.form.get('rows_display_outliers', '50')
        
        # Determine how many rows to show
        if rows_display == 'all':
            display_limit = len(detected_outliers)
        else:
            display_limit = min(int(rows_display), len(detected_outliers))
        
        outlier_table = detected_outliers.head(display_limit).to_html(classes="data-table outlier-table", index=False) if not detected_outliers.empty else None
        
        return render_template('index.html',
                             username=username,
                             outlier_logs=outlier_logs,
                             outlier_table=outlier_table,
                             show_handling_options=len(detected_outliers) > 0)
    except Exception as e:
        return render_template('index.html', username=username, error=f"Outlier detection failed: {str(e)}")


@app.route('/handle_outliers', methods=['POST'])
@login_required
def handle_outliers():
    """Handle detected outliers"""
    username = session.get('user')
    user_dir = get_user_dir(username)
    processed_path = session.get('processed_path')
    
    if not processed_path:
        return render_template('index.html', username=username, error="No processed data found")
    
    action = request.form.get('outlier_action', 'remove')
    
    try:
        df = pd.read_csv(processed_path)
        numeric_cols = df.select_dtypes(include=["int64", "float64"]).columns
        
        if action == "remove":
            # Recalculate outliers and remove
            z_scores = np.abs(zscore(df[numeric_cols]))
            df = df[(z_scores <= 3).all(axis=1)]
            logs = ["✅ Removed outliers"]
        else:  # transform
            for col in numeric_cols:
                Q1 = df[col].quantile(0.25)
                Q3 = df[col].quantile(0.75)
                IQR = Q3 - Q1
                lower_bound = Q1 - 1.5 * IQR
                upper_bound = Q3 + 1.5 * IQR
                df[col] = np.where(df[col] < lower_bound, lower_bound,
                                 np.where(df[col] > upper_bound, upper_bound, df[col]))
            logs = ["🔁 Transformed outliers using IQR capping"]
        
        # Save updated file
        filename = session.get('current_file', 'processed_data.csv')
        base_filename = os.path.splitext(filename)[0]
        new_path = os.path.join(user_dir, 'processed', f"outlier_handled_{base_filename}.csv")
        df.to_csv(new_path, index=False)
        
        session['processed_path'] = new_path
        session['processed_file'] = os.path.basename(new_path)
        
        # Get rows to display from form
        rows_display = request.form.get('rows_display_handle', '100')
        
        # Determine how many rows to show
        if rows_display == 'all':
            display_limit = len(df)
        else:
            display_limit = min(int(rows_display), len(df))
        
        table_html = df.head(display_limit).to_html(classes="data-table", index=False)
        
        # Set flag for download
        session['handled_outliers_ready'] = True
        
        return render_template('index.html',
                             username=username,
                             post_outlier_table=table_html,
                             outlier_logs=logs,
                             show_visualization=True)
    except Exception as e:
        return render_template('index.html', username=username, error=f"Failed to handle outliers: {str(e)}")


@app.route('/show_dtypes', methods=['POST'])
@login_required
def show_dtypes():
    """Show data types of columns"""
    username = session.get('user')
    processed_path = session.get('processed_path')
    
    if not processed_path:
        return render_template('index.html', username=username, error="No processed data available")
    
    try:
        df = pd.read_csv(processed_path)
        dtype_info = [f"{col}: {dtype}" for col, dtype in df.dtypes.items()]
        
        return render_template('index.html',
                             username=username,
                             dtype_info=dtype_info,
                             show_visualization=True)
    except Exception as e:
        return render_template('index.html', username=username, error=str(e))


@app.route('/get_columns_by_type', methods=['GET'])
@login_required
def get_columns_by_type():
    """Get columns categorized by type for visualization"""
    processed_path = session.get('processed_path')
    
    if not processed_path or not os.path.exists(processed_path):
        return jsonify({"success": False, "error": "No processed dataset available"})
    
    try:
        df = pd.read_csv(processed_path)
        
        # Clean column names - remove extra spaces
        df.columns = df.columns.str.strip()
        
        # Try to convert numeric-looking object columns
        for col in df.columns:
            if df[col].dtype == "object":
                try:
                    # Try to convert to numeric (removing $, commas, spaces)
                    df[col] = pd.to_numeric(df[col].astype(str).str.replace(r'[$,\s]', '', regex=True), errors='ignore')
                except:
                    pass
        
        # Get numeric and categorical columns
        numeric_cols = df.select_dtypes(include=["int64", "float64"]).columns.tolist()
        categorical_cols = df.select_dtypes(include=["object", "category"]).columns.tolist()
        
        # Also include datetime columns as categorical
        datetime_cols = df.select_dtypes(include=["datetime64"]).columns.tolist()
        categorical_cols.extend(datetime_cols)
        
        chart_type = request.args.get("chart_type", "bar")
        
        # Smart column suggestions based on chart type
        if chart_type in ["bar", "line"]:
            x_cols = categorical_cols if categorical_cols else df.columns.tolist()
            y_cols = numeric_cols if numeric_cols else df.columns.tolist()
        elif chart_type == "pie":
            x_cols = categorical_cols if categorical_cols else df.columns.tolist()
            y_cols = numeric_cols if numeric_cols else df.columns.tolist()
        else:
            x_cols = df.columns.tolist()
            y_cols = df.columns.tolist()
        
        return jsonify({
            "success": True,
            "x_cols": x_cols,
            "y_cols": y_cols,
            "all_cols": df.columns.tolist()
        })
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})


@app.route('/visualize', methods=['POST'])
@login_required
def visualize_chart():
    """Generate a single chart"""
    processed_file = session.get('processed_file')
    username = session.get('user')
    user_dir = get_user_dir(username)
    
    if not processed_file:
        return jsonify({"success": False, "error": "No processed data available"})
    
    try:
        chart_type = request.form.get("chart_type")
        x_col = request.form.get("x_col")
        y_col = request.form.get("y_col")
        color_col = request.form.get("color_col", "blue")
        
        if not x_col or not y_col:
            return jsonify({"success": False, "error": "Please select both X and Y columns"})
        
        chart_config, ai_text, error = generate_chart(processed_file, chart_type, x_col, y_col, color_col, user_dir)
        
        if error:
            return jsonify({"success": False, "error": error})
        
        return jsonify({
            "success": True,
            "chart_config": chart_config,
            "ai_text": ai_text
        })
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})


@app.route('/visualize_multiple', methods=['POST'])
@login_required
def visualize_multiple():
    """Generate multiple charts for dashboard"""
    processed_file = session.get('processed_file')
    username = session.get('user')
    user_dir = get_user_dir(username)
    
    if not processed_file:
        return jsonify({"success": False, "error": "No processed data available"})
    
    try:
        data = request.get_json()
        charts = data.get('charts', [])
        
        results = []
        for chart_spec in charts:
            chart_type = chart_spec.get('chart_type')
            x_col = chart_spec.get('x_col')
            y_col = chart_spec.get('y_col')
            color_col = chart_spec.get('color_col', 'blue')
            
            chart_config, ai_text, error = generate_chart(processed_file, chart_type, x_col, y_col, color_col, user_dir)
            
            if error:
                results.append({"success": False, "error": error})
            else:
                results.append({"success": True, "config": chart_config, "ai_text": ai_text})
        
        return jsonify({"success": True, "charts": results})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})


@app.route('/query', methods=['POST'])
@login_required
def ai_query():
    """AI-powered dataset query with CODE EXECUTION for 100% accuracy"""
    username = session.get('user')
    processed_path = session.get('processed_path')
    
    # Initialize message counter if not exists
    if 'ai_message_count' not in session:
        session['ai_message_count'] = 0
    
    # Check if user exceeded 5 messages limit
    if session['ai_message_count'] >= 5:
        limit_msg = """⚠️ **Message Limit Reached**

You've reached the limit of 5 AI questions per session.

💡 **To continue:**
- Refresh the page to reset
- Upload a new dataset
- Restart your analysis

This limit helps manage server resources. Thank you for understanding!"""
        
        if request.is_json or request.form.get('format') == 'json':
            return jsonify({"success": False, "message": limit_msg, "limit_reached": True})
        return render_template("index.html", username=username, ai_response=limit_msg)
    
    # Increment message counter
    session['ai_message_count'] += 1
    
    if not processed_path:
        if request.is_json or request.form.get('format') == 'json':
            return jsonify({"success": False, "message": "Please upload and process a dataset first."})
        return render_template("index.html", username=username, ai_response="Please upload and process a dataset first.")
    
    try:
        from query_executor import execute_pandas_query, smart_query_from_question
        from ai_query_generator import ai_generate_pandas_query
        import json
        
        user_query = request.form.get('user_query', '').strip()
        if not user_query:
            if request.is_json or request.form.get('format') == 'json':
                return jsonify({"success": False, "message": "Please provide a question."})
            return render_template("index.html", username=username, ai_response="Please provide a question.")
        
        # Get conversation history for context
        history_str = request.form.get('history', '[]')
        try:
            conversation_history = json.loads(history_str)
        except:
            conversation_history = []
        
        # Load dataset
        df = pd.read_csv(processed_path)
        
        # Step 1: Check for special modes (greeting, conversation)
        question_lower = user_query.lower().strip()
        
        # Greetings
        greetings = ['hey', 'hi', 'hello', 'hola', 'sup', 'wassup', 'yo']
        if question_lower in greetings or len(question_lower) <= 3:
            pandas_query = "GREETING"
        # Conversation mode - ONLY if user doesn't specify what they want
        elif any(word in question_lower for word in ['want to buy', 'wanna buy', 'help me choose']):
            # Check if user already mentioned specifics (brand, price, etc.)
            has_specifics = any(word in question_lower for word in ['maruti', 'honda', 'diesel', 'petrol', 'under', 'below', 'above'])
            if not has_specifics:
                pandas_query = "CONVERSATION_MODE"
            else:
                # User gave specifics - use AI to query directly!
                pandas_query = ai_generate_pandas_query(df, user_query)
        else:
            # Step 2: Use AI to generate pandas query (UNIVERSAL APPROACH!)
            # NO MORE RULES - AI writes the query based on actual dataset
            pandas_query = ai_generate_pandas_query(df, user_query)
        
        print(f"🔍 Query Type: {'Special Mode' if pandas_query in ['GREETING', 'CONVERSATION_MODE'] else 'AI Generated'}")
        print(f"🔍 Query: {pandas_query}")
        
        # Handle greetings
        if pandas_query == "GREETING":
            # Generate DYNAMIC greeting based on actual dataset
            numeric_cols = df.select_dtypes(include=['number']).columns.tolist()
            categorical_cols = df.select_dtypes(include=['object', 'category']).columns.tolist()
            
            # Smart examples based on actual columns
            examples = []
            
            # Find what kind of dataset this is
            if numeric_cols:
                first_num = numeric_cols[0]
                examples.append(f"- \"What has the highest {first_num}?\"")
                examples.append(f"- \"Average {first_num}?\"")
            
            if categorical_cols:
                first_cat = categorical_cols[0]
                examples.append(f"- \"Tell me about [specific {first_cat}]\"")
                examples.append(f"- \"How many different {first_cat}s?\"")
            
            examples.append(f"- \"Show me top 10 rows\"")
            
            greeting_response = f"""👋 Hello! I'm your data analyst assistant. 

I can help you analyze your dataset: **{session.get('current_file', 'Unknown')}**

📊 **Dataset Overview:**
- {df.shape[0]:,} rows
- {df.shape[1]} columns
- Columns: {', '.join(df.columns.tolist()[:5])}{'...' if len(df.columns) > 5 else ''}

Ask me things like:
{chr(10).join(examples)}

What would you like to know?"""
            
            if request.is_json or request.form.get('format') == 'json':
                return jsonify({"success": True, "message": greeting_response})
            return render_template("index.html", username=username, ai_response=greeting_response)
        
        # Handle conversation mode - when user wants personalized recommendations
        if pandas_query == "CONVERSATION_MODE":
            # Generate questions based on dataset  
            numeric_cols = df.select_dtypes(include=['number']).columns.tolist()
            categorical_cols = df.select_dtypes(include=['object', 'category']).columns.tolist()
            
            questions = []
            if categorical_cols:
                questions.append(f"- What {categorical_cols[0]} are you looking for?")
            if numeric_cols and len(numeric_cols) > 0:
                questions.append(f"- What's your budget range for {numeric_cols[0]}?")
            if categorical_cols and len(categorical_cols) > 1:
                questions.append(f"- Any preference for {categorical_cols[1]}?")
            
            conversation_response = f"""🤝 Great! I'd love to help you find the perfect match.

Let me ask you a few questions to understand your needs better:

{chr(10).join(questions)}

Answer any or all of these, and I'll recommend the best options from the dataset!"""
            
            if request.is_json or request.form.get('format') == 'json':
                return jsonify({"success": True, "message": conversation_response})
            return render_template("index.html", username=username, ai_response=conversation_response)
        
        # Step 2: Execute query safely
        success, query_result = execute_pandas_query(df, pandas_query)
        
        # Debug logging
        print(f"✅ Query Success: {success}")
        if not success:
            print(f"❌ Query Error: {query_result}")
        
        if not success:
            # Query failed - check if it's a search that needs better handling
            if 'tell me about' in user_query.lower() or 'about' in user_query.lower():
                # Extract search term
                search_term = user_query.lower().replace('tell me about', '').replace('about', '').strip()
                
                # Try simple search across all text columns
                try:
                    # Search in all string columns
                    mask = df.astype(str).apply(lambda x: x.str.contains(search_term, case=False, na=False)).any(axis=1)
                    result = df[mask]
                    
                    if len(result) == 0:
                        ai_response = f"❌ No results found for '{search_term}'.\n\nThe search didn't match any records. Try:\n- Checking spelling\n- Using partial name\n- Being more specific"
                    else:
                        # Found results!
                        query_result = result.head(5).to_string(max_cols=10)
                        ai_response = f"Found {len(result)} match(es) for '{search_term}'.\n\n📊 **Details:**\n{query_result}"
                except Exception as e:
                    ai_response = f"❌ Search error. Try asking: 'Show me students with [name]' or 'Find [name]'"
            else:
                # Generic error
                ai_response = f"❌ Sorry, I couldn't process that query. Try asking differently, like:\n- 'Who has the highest [column name]?'\n- 'Tell me about [name]'\n- 'How many [category]?'"
        else:
            # Query succeeded! Check if result is empty
            result_is_empty = False
            
            # Check if result is a number (like len() or .shape[0])
            is_scalar_number = False
            try:
                # If result is just a number, it's valid!
                if isinstance(query_result, str) and query_result.strip().isdigit():
                    is_scalar_number = True
                    ai_response = f"The answer is: **{query_result.strip()}**"
            except:
                pass
            
            # Check if result is empty (only for DataFrames)
            if not is_scalar_number and isinstance(query_result, str):
                if 'Empty DataFrame' in query_result or query_result.strip() == '' or len(query_result) < 10:
                    result_is_empty = True
            
            if result_is_empty:
                # No results found - be clear about it
                ai_response = f"❌ No results found for '{user_query}'.\n\nThe search didn't match any records in the dataset. Try:\n- Checking spelling\n- Using partial names\n- Being more specific"
            else:
                # Have results! Give concise explanation
                prompt = f"""You are a helpful data assistant. Give a BRIEF, FRIENDLY answer (2-3 sentences max).

User asked: "{user_query}"

Here's the actual data:
{query_result}

Rules:
1. Be conversational and friendly
2. Use FULL names/numbers from the data above
3. Keep it SHORT but COMPLETE (2-3 sentences)
4. Don't say "based on the data" - just answer directly
5. If multiple people, mention ALL of them clearly

Answer:"""
                
                # FIXED: Increased max_tokens to avoid cutoff
                ai_explanation = get_ai_response(prompt, temperature=0.2, max_tokens=400)
                
                # Show response + data
                ai_response = f"{ai_explanation}\n\n📊 **Details:**\n{query_result}"
        
        print(f"✅ Response: {ai_response[:150]}...")
        
        # Log query activity
        log_query(username, user_query, ai_response)
        
        # Return response
        if request.is_json or request.form.get('format') == 'json':
            return jsonify({"success": True, "message": ai_response})
        
        return render_template("index.html", username=username, ai_response=ai_response)
    
    except Exception as e:
        error_msg = f"Error: {str(e)}"
        print(f"❌ Error in AI query: {e}")
        if request.is_json or request.form.get('format') == 'json':
            return jsonify({"success": False, "message": error_msg})
        return render_template("index.html", username=username, ai_response=error_msg)



@app.route('/download_processed')
@login_required
def download_processed():
    """Download processed dataset"""
    processed_path = session.get('processed_path')
    
    if not processed_path or not os.path.exists(processed_path):
        return "No processed file available", 404
    
    return send_file(processed_path, as_attachment=True)


@app.route('/download_outliers')
@login_required
def download_outliers():
    """Download outlier data"""
    username = session.get('user')
    user_dir = get_user_dir(username)
    outlier_path = os.path.join(user_dir, 'outliers.csv')
    
    if not os.path.exists(outlier_path):
        return "No outlier file available", 404
    
    return send_file(outlier_path, as_attachment=True)


# Profile & Dashboard Routes
@app.route('/profile')
@login_required
def profile():
    """User profile page"""
    username = session.get('user')
    from auth import get_user
    user = get_user(username)
    
    stats = get_user_stats(username)
    activity = get_user_activity(username)
    dashboards = get_user_dashboards(username)
    
    return render_template('profile.html',
                         username=username,
                         user=user,
                         stats=stats,
                         activity=activity,
                         dashboards=dashboards)


@app.route('/save_dashboard', methods=['POST'])
@login_required
def save_dashboard_route():
    """Save dashboard configuration"""
    username = session.get('user')
    data = request.get_json()
    
    dashboard_name = data.get('dashboard_name')
    charts = data.get('charts', [])
    
    if not dashboard_name:
        return jsonify({"success": False, "error": "Dashboard name required"})
    
    success, result = save_dashboard(username, dashboard_name, charts)
    
    if success:
        return jsonify({
            "success": True,
            "dashboard_id": result['dashboard_id'],
            "share_token": result['share_token'],
            "share_url": f"{request.host_url}share/{result['share_token']}"
        })
    else:
        return jsonify({"success": False, "error": result})


@app.route('/my_dashboards')
@login_required
def my_dashboards():
    """View all user dashboards"""
    username = session.get('user')
    dashboards = get_user_dashboards(username)
    return render_template('dashboards.html', username=username, dashboards=dashboards)


@app.route('/dashboard/<dashboard_id>')
@login_required
def view_dashboard(dashboard_id):
    """View specific dashboard"""
    username = session.get('user')
    # Implementation for viewing dashboard
    return render_template('dashboard_view.html', username=username)


@app.route('/delete_dashboard/<dashboard_id>', methods=['POST'])
@login_required
def delete_dashboard_route(dashboard_id):
    """Delete dashboard"""
    username = session.get('user')
    success = delete_dashboard(dashboard_id, username)
    
    if success:
        return jsonify({"success": True})
    else:
        return jsonify({"success": False, "error": "Failed to delete dashboard"})


@app.route('/toggle_dashboard_public/<dashboard_id>', methods=['POST'])
@login_required
def toggle_dashboard_public(dashboard_id):
    """Toggle dashboard public/private"""
    data = request.get_json()
    is_public = data.get('is_public', False)
    
    success = update_dashboard_public_status(dashboard_id, is_public)
    
    if success:
        return jsonify({"success": True})
    else:
        return jsonify({"success": False, "error": "Failed to update dashboard"})


# Public Share Route
@app.route('/share/<share_token>')
def share_dashboard(share_token):
    """Public dashboard view (no login required)"""
    dashboard = get_dashboard_by_token(share_token)
    
    if not dashboard:
        return "Dashboard not found", 404
    
    if not dashboard.get('is_public', False):
        return "This dashboard is private", 403
    
    return render_template('share_view.html', dashboard=dashboard)


# Download Routes
@app.route('/download_csv')
@login_required
def download_csv():
    """Download processed data as CSV"""
    processed_path = session.get('processed_path')
    
    if not processed_path or not os.path.exists(processed_path):
        return "No processed file available", 404
    
    return send_file(processed_path, as_attachment=True, download_name='processed_data.csv')


@app.route('/download_excel')
@login_required
def download_excel():
    """Download processed data as Excel"""
    processed_path = session.get('processed_path')
    
    if not processed_path or not os.path.exists(processed_path):
        return "No processed file available", 404
    
    try:
        # Read CSV and convert to Excel
        df = pd.read_csv(processed_path)
        excel_path = processed_path.replace('.csv', '.xlsx')
        df.to_excel(excel_path, index=False, engine='openpyxl')
        
        return send_file(excel_path, as_attachment=True, download_name='processed_data.xlsx')
    except Exception as e:
        return f"Error creating Excel file: {str(e)}", 500


if __name__ == '__main__':
    app.run(debug=True, port=5000)