"""
AI-Powered Query Generator - Simplified & Working
"""
from ai_handler import get_ai_response
import pandas as pd


def ai_generate_pandas_query(df: pd.DataFrame, user_question: str) -> str:
    """Generate pandas query using AI - truly universal"""
    
    # Log column names for debugging
    print(f"📋 Dataset Columns: {df.columns.tolist()}")
    
    # Get 2 sample rows
    sample = df.head(2).to_dict('records')
    cols = df.columns.tolist()
    
    prompt = f"""Generate ONE LINE pandas code.

Dataset columns: {cols}
First row example: {sample[0]}

Question: {user_question}

Examples:
- "all maruti cars" → df[df['name'].str.contains('maruti',case=False,na=False)][['name','selling_price']].head(10)
- "highest price" → df.nlargest(5,'selling_price')[['name','selling_price']]
- "how many total" → len(df)
- "how many maruti" → len(df[df['name'].str.contains('maruti',case=False)])

Return ONLY the code, ONE line, starting with df or len():"""
    
    # FIXED: Increased max_tokens from 100 to 300
    code = get_ai_response(prompt, temperature=0.1, max_tokens=300).strip()
    
    # Clean up
    if '```' in code:
        code = code.split('```')[1].replace('python','').strip()
    
    # Get first line that starts with df or len
    for line in code.split('\n'):
        line = line.strip()
        if line.startswith('df') or line.startswith('len('):
            code = line.strip()
            break
    
    print(f"🤖 AI Code: {code}")
    return code
