"""
Safe Pandas Query Executor
Executes AI-generated pandas queries in a controlled environment
Works for ANY dataset type
"""
import pandas as pd
import numpy as np
import re
from typing import Any, Tuple

# Allowed pandas operations (whitelist)
ALLOWED_OPERATIONS = [
    'head', 'tail', 'describe', 'info', 'shape', 'columns', 'dtypes',
    'isnull', 'isna', 'sum', 'mean', 'median', 'std', 'min', 'max',
    'count', 'value_counts', 'unique', 'nunique', 'sort_values',
    'nlargest', 'nsmallest', 'groupby', 'agg', 'loc', 'iloc',
    'query', 'where', 'filter', 'select_dtypes', 'corr',
    'str.contains', 'str.lower', 'str.upper', 'astype'
]

# Forbidden patterns for security
FORBIDDEN_PATTERNS = [
    r'import\s+', r'eval\(', r'exec\(', r'__', r'open\(',
    r'file\(', r'os\.', r'sys\.', r'subprocess', r'compile\('
]


def is_query_safe(query: str) -> Tuple[bool, str]:
    """
    Check if the pandas query is safe to execute
    """
    # Check for forbidden patterns
    for pattern in FORBIDDEN_PATTERNS:
        if re.search(pattern, query, re.IGNORECASE):
            return False, f"Forbidden operation detected: {pattern}"
    
    # Must start with 'df'
    if not query.strip().startswith('df'):
        return False, "Query must start with 'df'"
    
    return True, "Safe"


def execute_pandas_query(df: pd.DataFrame, query: str, max_rows: int = 50) -> Tuple[bool, Any]:
    """
    Safely execute a pandas query on the dataframe
    
    Args:
        df: The dataframe to query
        query: The pandas query string (e.g., "df.nlargest(5, 'column')")
        max_rows: Maximum rows to return
    
    Returns:
        (success: bool, result: str or error message)
    """
    try:
        # Security check
        is_safe, msg = is_query_safe(query)
        if not is_safe:
            return False, f"Security Error: {msg}"
        
        # Create safe execution environment
        safe_globals = {
            'df': df,
            'pd': pd,
            'np': np,
            '__builtins__': {}  # Disable built-in functions
        }
        
        # Execute query
        result = eval(query, safe_globals, {})
        
        # Format result based on type
        if isinstance(result, pd.DataFrame):
            if len(result) > max_rows:
                result_str = f"{result.head(max_rows).to_string()}\n\n... ({len(result)} total rows, showing first {max_rows})"
            else:
                result_str = result.to_string()
        elif isinstance(result, pd.Series):
            if len(result) > max_rows:
                result_str = f"{result.head(max_rows).to_string()}\n\n... ({len(result)} total items, showing first {max_rows})"
            else:
                result_str = result.to_string()
        else:
            result_str = str(result)
        
        return True, result_str
    
    except Exception as e:
        return False, f"Query Error: {str(e)}"


def generate_query_suggestions(df: pd.DataFrame, user_question: str) -> str:
    """
    Generate example queries based on the dataset structure
    Universal for any dataset type
    """
    numeric_cols = df.select_dtypes(include=['number']).columns.tolist()
    categorical_cols = df.select_dtypes(include=['object', 'category']).columns.tolist()
    
    suggestions = "Example queries you can ask me to execute:\n\n"
    
    # Numeric column suggestions (if any)
    if numeric_cols:
        first_num = numeric_cols[0]
        suggestions += f"For numeric analysis:\n"
        suggestions += f"- df.nlargest(10, '{first_num}')  # Top 10 by {first_num}\n"
        suggestions += f"- df['{first_num}'].describe()  # Statistics\n"
        suggestions += f"- df.groupby('{categorical_cols[0]}')['{first_num}'].mean()  # Average by category\n\n"
    
    # Categorical column suggestions (if any)
    if categorical_cols:
        first_cat = categorical_cols[0]
        suggestions += f"For categorical analysis:\n"
        suggestions += f"- df['{first_cat}'].value_counts()  # Count by category\n"
        suggestions += f"- df[df['{first_cat}'].str.contains('keyword')]  # Search\n\n"
    
    # Universal queries
    suggestions += "Universal queries:\n"
    suggestions += "- df.head(10)  # First 10 rows\n"
    suggestions += "- df.describe()  # Statistical summary\n"
    suggestions += "- df.shape  # Dataset dimensions\n"
    
    return suggestions


def smart_query_from_question(df: pd.DataFrame, question: str) -> str:
    """
    Convert natural language question to pandas query
    IMPROVED: Better column detection and output formatting
    """
    question_lower = question.lower().strip()
    
    # Handle greetings and casual messages - return special marker
    greetings = ['hey', 'hi', 'hello', 'hola', 'sup', 'wassup', 'yo']
    if question_lower in greetings or len(question_lower) <= 3:
        return "GREETING"  # Special marker for greetings
    
    # Detect when user wants a CONVERSATION vs just data query
    conversation_triggers = [
        'want to buy', 'wanna buy', 'looking for', 'need to find',
        'suggest', 'recommend', 'help me choose', 'help me find',
        'ask me questions', 'interview me'
    ]
    if any(trigger in question_lower for trigger in conversation_triggers):
        return "CONVERSATION_MODE"  # AI should ask questions, not just return data
    
    numeric_cols = df.select_dtypes(include=['number']).columns.tolist()
    categorical_cols = df.select_dtypes(include=['object', 'category']).columns.tolist()
    all_cols = df.columns.tolist()
    
    # Find best matching numeric column for the question
    def find_numeric_column(keywords):
        """Find numeric column that matches keywords"""
        for keyword in keywords:
            for col in numeric_cols:
                if keyword in col.lower():
                    return col
        return numeric_cols[0] if numeric_cols else None
    
    # Find best matching categorical column
    def find_categorical_column(keywords):
        """Find categorical column that matches keywords"""
        for keyword in keywords:
            for col in categorical_cols:
                if keyword in col.lower():
                    return col
        return categorical_cols[0] if categorical_cols else None
    
    # Determine key columns to display (name column + value column)
    def get_display_columns(value_col):
        """Get relevant columns to display in result"""
        # Common name column patterns
        name_keywords = ['name', 'student', 'customer', 'product', 'item', 'title', 'car', 'model', 'brand']
        name_col = None
        
        for keyword in name_keywords:
            for col in categorical_cols:
                if keyword in col.lower():
                    name_col = col
                    break
            if name_col:
                break
        
        if name_col and value_col:
            return [name_col, value_col]
        elif name_col:
            return [name_col]
        elif value_col:
            return [value_col]
        return all_cols[:3]
    
    # Price / Cost / Value queries (for products, cars, etc.)
    if any(word in question_lower for word in ['price', 'cost', 'expensive', 'cheap', 'value', 'amount']):
        price_col = find_numeric_column(['price', 'selling_price', 'cost', 'value', 'amount', 'rate'])
        if price_col:
            display_cols = get_display_columns(price_col)
            
            if any(word in question_lower for word in ['highest', 'maximum', 'max', 'expensive', 'most']):
                return f"df.nlargest(5, '{price_col}')[{display_cols}]"
            elif any(word in question_lower for word in ['lowest', 'minimum', 'min', 'cheap', 'least']):
                return f"df.nsmallest(5, '{price_col}')[{display_cols}]"
            elif 'average' in question_lower or 'mean' in question_lower:
                return f"df['{price_col}'].mean()"
    
    # CGPA / GPA / Grade queries
    if any(word in question_lower for word in ['cgpa', 'gpa', 'grade', 'marks', 'score']):
        cgpa_col = find_numeric_column(['cgpa', 'gpa', 'grade', 'marks', 'score', 'percentage'])
        if cgpa_col:
            display_cols = get_display_columns(cgpa_col)
            
            if any(word in question_lower for word in ['highest', 'maximum', 'max', 'top', 'best']):
                # Get top 5 for better context
                return f"df.nlargest(5, '{cgpa_col}')[{display_cols}]"
            elif any(word in question_lower for word in ['lowest', 'minimum', 'min', 'bottom', 'worst']):
                return f"df.nsmallest(5, '{cgpa_col}')[{display_cols}]"
            elif 'average' in question_lower or 'mean' in question_lower:
                return f"df['{cgpa_col}'].mean()"
    
    # Highest/Maximum queries (generic)
    if any(word in question_lower for word in ['highest', 'maximum', 'max', 'top', 'best']):
        if numeric_cols:
            # Try to find mentioned column
            for col in numeric_cols:
                if col.lower() in question_lower:
                    display_cols = get_display_columns(col)
                    return f"df.nlargest(5, '{col}')[{display_cols}]"
            # Default to first numeric column
            default_col = numeric_cols[0]
            display_cols = get_display_columns(default_col)
            return f"df.nlargest(5, '{default_col}')[{display_cols}]"
    
    # Lowest/Minimum queries
    if any(word in question_lower for word in ['lowest', 'minimum', 'min', 'bottom', 'worst']):
        if numeric_cols:
            for col in numeric_cols:
                if col.lower() in question_lower:
                    display_cols = get_display_columns(col)
                    return f"df.nsmallest(5, '{col}')[{display_cols}]"
            default_col = numeric_cols[0]
            display_cols = get_display_columns(default_col)
            return f"df.nsmallest(5, '{default_col}')[{display_cols}]"
    
    # Average/Mean queries
    if any(word in question_lower for word in ['average', 'mean']):
        if numeric_cols:
            for col in numeric_cols:
                if col.lower() in question_lower:
                    return f"df['{col}'].mean()"
            return f"df[{numeric_cols}].mean()"
    
    # Count queries
    if any(word in question_lower for word in ['how many', 'count', 'number of']):
        if categorical_cols:
            for col in categorical_cols:
                if col.lower() in question_lower:
                    return f"df['{col}'].value_counts().head(10)"
            return f"df['{categorical_cols[0]}'].value_counts().head(10)"
        return "len(df)"
    
    # "Tell me about" or search for specific person/item
    if 'about' in question_lower or 'tell me' in question_lower:
        # Extract search term (word after "about" or last significant word)
        words = question_lower.split()
        search_terms = []
        
        # Get words after 'about'
        if 'about' in words:
            idx = words.index('about')
            search_terms = words[idx+1:]
        else:
            # Get last 2-3 words
            search_terms = words[-3:]
        
        search_query = ' '.join(search_terms)
        
        # Try to find in name columns first
        name_col = find_categorical_column(['name', 'student', 'customer', 'title'])
        if name_col:
            return f"df[df['{name_col}'].astype(str).str.contains('{search_query}', case=False, na=False)]"
        
        # Search across all text columns
        return f"df[df.astype(str).apply(lambda x: x.str.contains('{search_query}', case=False, na=False)).any(axis=1)]"
    
    # Search for specific value in any column
    for col in all_cols:
        col_lower = col.lower()
        if col_lower in question_lower:
            words = question_lower.split()
            try:
                col_index = words.index(col_lower.split()[0])
                if col_index + 1 < len(words):
                    search_term = words[col_index + 1]
                    return f"df[df['{col}'].astype(str).str.contains('{search_term}', case=False, na=False)]"
            except:
                pass
    
    # Default: show summary statistics or head
    if 'describe' in question_lower or 'summary' in question_lower:
        return "df.describe()"
    
    # Default: show first 10 rows
    return "df.head(10)"

