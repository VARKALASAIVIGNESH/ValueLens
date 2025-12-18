import pandas as pd
import os
import io
import base64
import numpy as np
from scipy.stats import zscore

def clean_and_map(df, filename='data.csv', fill_strategy='drop', user_dir=''):
    logs = []
    imputed_cells = []

    # Remove Duplicates
    initial_rows = df.shape[0]
    df.drop_duplicates(inplace=True)
    final_rows = df.shape[0]
    removed = initial_rows - final_rows
    if removed >= 0:
        logs.append(f"Removed {removed} duplicate rows.")

    # Check and Handle Nulls
    null_counts = df.isnull().sum()
    total_nulls = null_counts.sum()
    logs.append(f"Found {total_nulls} missing values.")

    cleaned_df = df.copy()

    if total_nulls > 0:
        if fill_strategy == 'drop':
            cleaned_df.dropna(inplace=True)
            logs.append("Dropped rows containing missing values.")

        elif fill_strategy == 'ffill':
            null_locs = cleaned_df.isnull()
            cleaned_df.ffill(inplace=True)
            logs.append("Forward filled missing values.")
            imputed_cells = [(i, col) for col in cleaned_df.columns for i in cleaned_df.index if null_locs.at[i, col]]

        elif fill_strategy == 'bfill':
            null_locs = cleaned_df.isnull()
            cleaned_df.bfill(inplace=True)
            logs.append("Backward filled missing values.")
            imputed_cells = [(i, col) for col in cleaned_df.columns for i in cleaned_df.index if null_locs.at[i, col]]

        elif fill_strategy in ['mean', 'mode']:
            for col in cleaned_df.columns:
                if cleaned_df[col].isnull().sum() > 0:
                    null_mask = cleaned_df[col].isnull()
                    indices = cleaned_df[null_mask].index.tolist()

                    if fill_strategy == 'mean' and pd.api.types.is_numeric_dtype(cleaned_df[col]):
                        value = cleaned_df[col].mean()
                    elif fill_strategy == 'mode':
                        value = cleaned_df[col].mode().iloc[0] if not cleaned_df[col].mode().empty else None
                    else:
                        continue  # Skip if value cannot be computed

                    cleaned_df.loc[null_mask, col] = value
                    imputed_cells.extend([(idx, col) for idx in indices])
            logs.append(f"Filled missing values using {fill_strategy} strategy.")

        else:
            logs.append(f"Unknown fill strategy '{fill_strategy}' - no changes made.")
    else:
        logs.append("No missing values to process.")
    

    # Save cleaned file to user-specific directory
    processed_dir = os.path.join(user_dir, 'processed') if user_dir else 'processed'
    os.makedirs(processed_dir, exist_ok=True)
    save_path = os.path.join(processed_dir, f"cleaned_{filename}")
    cleaned_df.to_csv(save_path, index=False)
    # logs.append(f"Cleaned file saved to: {save_path}")  # Removed - download buttons available

    return cleaned_df, save_path, logs, imputed_cells

def detect_and_handle_outliers(df, method='zscore', action='remove', col_x=None, col_y=None):
    logs = []
    outlier_info = []
    outlier_rows = pd.DataFrame()
    numeric_cols = df.select_dtypes(include=[np.number]).columns

    if len(numeric_cols) == 0:
        logs.append("No numeric columns found for outlier detection.")
        return df, logs, None, outlier_rows

    if method == 'zscore':
        try:
            z_scores = df[numeric_cols].apply(zscore)
            outlier_mask = (np.abs(z_scores) > 3).any(axis=1)
            outlier_rows = df[outlier_mask]
            logs.append(f"Z-score method: Detected {len(outlier_rows)} outliers.")
        except Exception as e:
            logs.append(f"Error in Z-score calculation: {str(e)}")
            return df, logs, None, outlier_rows
    
    elif method == 'iqr':
        for col in numeric_cols:
            try:
                Q1 = df[col].quantile(0.25)
                Q3 = df[col].quantile(0.75)
                IQR = Q3 - Q1
                
                # Check for division by zero
                if IQR == 0:
                    logs.append(f"Column '{col}' has IQR = 0, skipping outlier detection.")
                    continue
                    
                mask = (df[col] < (Q1 - 1.5 * IQR)) | (df[col] > (Q3 + 1.5 * IQR))
                outlier_info.extend(df[mask].to_dict('records'))
                outlier_rows = pd.concat([outlier_rows, df[mask]])
            except Exception as e:
                logs.append(f"Error processing column '{col}' with IQR method: {str(e)}")
                continue
                
        logs.append(f"IQR method: Detected {len(outlier_rows)} outliers.")
    
    # handle action
    df_handled = df.copy()
    if action == 'remove':
        df_handled = df.drop(outlier_rows.index)
        logs.append(f"Removed {len(outlier_rows)} rows as outliers.")
    elif action == 'transform':
        for col in numeric_cols:
            try:
                lower = df[col].quantile(0.01)
                upper = df[col].quantile(0.99)
                df_handled[col] = np.where(df[col] < lower, lower,
                                     np.where(df[col] > upper, upper, df[col]))
            except Exception as e:
                logs.append(f"Error transforming outliers in column '{col}': {str(e)}")
                continue
        logs.append(f"Transformed outliers by capping values at 1st and 99th percentiles.")

    return df_handled, logs, None, outlier_rows

# def convert_object_columns_to_int(df, selected_columns, filename='data.csv'):
#     conversion_logs = []

#     if df is None or selected_columns is None:
#         conversion_logs.append("⚠ No dataframe or columns provided for conversion.")
#         return df, conversion_logs, None

#     for col in selected_columns:
#         if col not in df.columns:
#             conversion_logs.append(f"⚠ Column '{col}' not found in the dataset.")
#             continue

#         if df[col].dtype != 'object':
#             conversion_logs.append(f"⛔ Column '{col}' is not of object type (current type: {df[col].dtype}).")
#             continue

#         try:
#             # Convert to numeric, invalid parsing becomes NaN
#             converted_series = pd.to_numeric(df[col], errors='coerce')

#             # Count invalid rows (that cannot be converted)
#             invalid_rows = converted_series.isna() & df[col].notna()
#             dropped_rows = invalid_rows.sum()

#             # Replace column with converted series
#             df[col] = converted_series

#             # Drop rows where conversion failed
#             if dropped_rows > 0:
#                 df = df.dropna(subset=[col])

#             df[col] = df[col].astype('int64')

#             conversion_logs.append(f"✅ Successfully converted '{col}' to int. Dropped {dropped_rows} invalid rows.")

#         except Exception as e:
#             conversion_logs.append(f"❌ Failed to convert '{col}' due to error: {str(e)}")

#     if selected_columns:
#         try:
#             base_filename = os.path.splitext(filename)[0]
#             output_path = os.path.join('processed', f'converted_{base_filename}.csv')
#             df.to_csv(output_path, index=False)
#             conversion_logs.append(f"💾 Final cleaned dataset saved to: {output_path}")
#             return df, conversion_logs, output_path
#         except Exception as e:
#             conversion_logs.append(f"❌ Error saving converted file: {str(e)}")
#             return df, conversion_logs, None

#     return df, conversion_logs, None