# train_model.py
"""
Train a PCOS risk prediction model from the uploaded dataset and save a Pipeline to pcos_model.pkl.

This script performs:
1. Data loading and standardization of column names, specifically handling the target column first.
2. Robustly converts numeric columns to float, handling non-numeric errors.
3. **Explicitly coerces categorical features to string type to prevent type conflicts in the pipeline.**
4. Feature selection and creation of a scikit-learn preprocessing pipeline.
5. Training a Logistic Regression model.
6. Saving the complete preprocessor + model (Pipeline) to pcos_model.pkl.
"""
import argparse
import os
import re
import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.metrics import accuracy_score 

# --- Configuration / Paths ---
OUTPUT_MODEL = "pcos_model.pkl"
DEFAULT_INPUT_PATH = "PCOS_data.csv" # Ensure this matches your file name

# Simplified Feature Set for the Prediction API
NUM_FEATURES = [
    'Age (yrs)', 'BMI', 'Waist:Hip Ratio', 'AMH(ng/mL)', 
    'Follicle No. (L)', 'Follicle No. (R)'
]
BIN_FEATURES = [
    'hair growth(Y/N)', 'Pimples(Y/N)', 'Fast food (Y/N)'
]
CAT_FEATURES = ['Blood Group'] # Keeping one categorical for structure

# Use the exact, raw name from the CSV for the target column
TARGET_COL = 'PCOS (Y/N)' 

def clean_column_name(col_name: str) -> str:
    """Standardize column names by stripping whitespace and normalizing case."""
    col_name = col_name.strip()
    # Replace non-alphanumeric characters (except parentheses, which we keep for units) with a space/nothing
    # We will use a more restrictive regex for features to ensure consistent, readable names
    col_name = re.sub(r'[^a-zA-Z0-9\s\(\)\.\:]', '', col_name).strip()
    return col_name

def load_and_clean_data(input_path: str) -> pd.DataFrame:
    """Load data and apply basic cleaning and column standardization."""
    # Declare global variables BEFORE any usage or assignment inside the function
    global NUM_FEATURES, BIN_FEATURES, CAT_FEATURES 

    df = pd.read_csv(input_path)
    
    # 1. Ensure the raw target column exists and rename it immediately.
    # This is the most reliable way to handle the target column name.
    if TARGET_COL in df.columns:
        df = df.rename(columns={TARGET_COL: 'PCOS_target'})
    elif TARGET_COL.strip() in df.columns: # Account for potential leading/trailing spaces in the raw CSV
        df = df.rename(columns={TARGET_COL.strip(): 'PCOS_target'})
    else:
        # Final check if the target was missed due to invisible chars. Find the column based on key words.
        # However, for now, we rely on the exact match and fail if it's not found.
        raise ValueError(f"Could not find or rename the target column ('{TARGET_COL}'). Please check the column name in your CSV file.")


    # 2. Standardize all feature column names
    # Create a mapping of old cleaned names to new cleaned names
    name_mapping = {}
    for col in df.columns:
        if col != 'PCOS_target':
            # Apply the cleaning function to all non-target columns
            name_mapping[col] = clean_column_name(col)
    
    df = df.rename(columns=name_mapping)

    # 3. Update feature lists to use the newly cleaned/standardized names
    
    # Generate expected cleaned names for the global feature lists
    cleaned_num_features = [clean_column_name(col) for col in NUM_FEATURES]
    cleaned_bin_features = [clean_column_name(col) for col in BIN_FEATURES]
    cleaned_cat_features = [clean_column_name(col) for col in CAT_FEATURES]

    # Combine BIN and CAT features temporarily for robust feature selection
    ALL_CAT_FEATURES = cleaned_bin_features + cleaned_cat_features

    # Re-apply feature selection on the cleaned dataframe and update global lists
    all_features = cleaned_num_features + ALL_CAT_FEATURES + ['PCOS_target']
    
    # Keep only columns we are sure about
    # Note: Use a set comprehension for faster checking, then convert back to list for ordering
    existing_cols = set(df.columns)
    df = df[[col for col in all_features if col in existing_cols]]
    
    # Now update the feature lists (global variables) to the actual names remaining in the DF
    NUM_FEATURES = [col for col in cleaned_num_features if col in existing_cols]
    
    # **KEY CHANGE:** Re-define CAT_FEATURES to include both original categorical and binary features
    CAT_FEATURES = [col for col in ALL_CAT_FEATURES if col in existing_cols]
    
    # For safety, ensure the old BIN_FEATURES list is empty or updated if it was used elsewhere
    BIN_FEATURES = [] 
    
    # 4. CRITICAL FIX 1: Coerce numeric columns to float, turning bad strings (like 'a') into NaN
    print("Coercing numeric columns to float...")
    for col in NUM_FEATURES:
        if col in df.columns:
            # errors='coerce' will turn any value that can't be parsed as a number into NaN
            df[col] = pd.to_numeric(df[col], errors='coerce')
            
    # 5. CRITICAL FIX 2: Coerce categorical columns (including 0/1 binary) to object/string type
    # This prevents the categorical imputer (which uses fill_value='missing', a string)
    # from throwing an error when applied to a column pandas thinks is numeric.
    print("Coercing categorical columns to object...")
    for col in CAT_FEATURES:
        if col in df.columns:
            # Convert anything in CAT_FEATURES (Blood Group, 0/1 binary flags) to string/object
            df[col] = df[col].astype(str)
        
    return df

def build_and_train(df: pd.DataFrame, target_col: str = 'PCOS_target') -> Pipeline:
    """Build the scikit-learn Pipeline and train the model."""
    
    # 1. Define Preprocessing Steps
    # Numeric pipeline: Impute missing values with the mean, then scale the features
    numeric_transformer = Pipeline(steps=[
        ('imputer', SimpleImputer(strategy='mean')),
        ('scaler', StandardScaler())
    ])

    # Categorical pipeline (used for both original CAT and BIN features): 
    # Impute missing values with 'missing' (string), then One-Hot Encode
    categorical_transformer = Pipeline(steps=[
        # Use 'missing' for string imputation
        ('imputer', SimpleImputer(strategy='constant', fill_value='missing')),
        ('onehot', OneHotEncoder(handle_unknown='ignore'))
    ])
    
    # 2. Combine Preprocessors using ColumnTransformer
    preprocessor = ColumnTransformer(
        transformers=[
            ('num', numeric_transformer, NUM_FEATURES),
            # CAT_FEATURES now includes both original categorical and binary features, all as strings
            ('cat', categorical_transformer, CAT_FEATURES),
        ],
        remainder='drop' # Drop any columns not explicitly selected
    )
    
    # 3. Create the Full Pipeline (Preprocessor + Model)
    # Using Logistic Regression as a simple, interpretable model
    clf_pipeline = Pipeline(steps=[
        ('preprocessor', preprocessor),
        ('classifier', LogisticRegression(random_state=42, solver='liblinear'))
    ])
    
    # 4. Prepare Data for Training
    features = NUM_FEATURES + CAT_FEATURES # Only use the updated NUM and CAT lists
    
    # This line now only uses the confirmed existing columns
    X = df[features]
    y = df[target_col]

    # Handle imbalanced data by checking target distribution (not implemented for simplicity, but noted)
    print(f"Target distribution (0=No PCOS, 1=PCOS): \n{y.value_counts()}")

    # Split data (80% train, 20% test)
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42, stratify=y)
    
    # 5. Train the Pipeline
    print("Fitting model...")
    clf_pipeline.fit(X_train, y_train)
    print("Model trained.")
    
    # 6. Evaluate (Optional, but good practice)
    y_pred = clf_pipeline.predict(X_test)
    
    print("\n--- Model Evaluation (Test Set) ---")
    print(f"Accuracy: {accuracy_score(y_test, y_pred):.4f}")
    print("----------------------------------")
    
    return clf_pipeline

def main():
    parser = argparse.ArgumentParser(description="Train and save a PCOS prediction model.")
    # The default is correctly set to PCOS_data.csv
    parser.add_argument("--input", type=str, default=DEFAULT_INPUT_PATH, 
                        help=f"Path to the input data file (default: {DEFAULT_INPUT_PATH})")
    args = parser.parse_args()

    input_path = args.input
    
    # Check if the input file exists using the path provided in arguments (or the default)
    if not os.path.exists(input_path):
        # The error message now uses the dynamic input_path, which should show 'PCOS_data.csv' 
        # unless a different file was specified via the command line.
        print(f"Error: Input file not found: {input_path}. Please ensure '{DEFAULT_INPUT_PATH}' is in the current directory.")
        return

    print("Loading and cleaning data...")
    try:
        df_cleaned = load_and_clean_data(input_path)
    except ValueError as e:
        print(f"Training failed: {e}")
        return

    # Filter only the columns we need for training to prevent accidental leakage
    # required_cols = NUM_FEATURES + BIN_FEATURES + CAT_FEATURES + ['PCOS_target']
    # NOTE: df_filtered is now already created and filtered inside load_and_clean_data
    
    print("Training model...")
    try:
        clf_pipeline = build_and_train(df_cleaned)
    except Exception as e:
        print(f"Training failed: {e}")
        # Print stack trace for debugging if the error is not a ValueError
        if not isinstance(e, ValueError):
             import traceback
             traceback.print_exc()
        return

    # Persist model
    joblib.dump(clf_pipeline, OUTPUT_MODEL)
    print(f"\nSuccessfully saved trained model (Pipeline) to {OUTPUT_MODEL}")

if __name__ == '__main__':
    # You may need to run this command in your terminal before updating app.py:
    # python train_model.py
    # This will generate the pcos_model.pkl file.
    main()
