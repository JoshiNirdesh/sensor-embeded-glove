import pandas as pd
import numpy as np
import joblib
from sklearn.model_selection import train_test_split, GridSearchCV, StratifiedKFold, cross_val_score
from sklearn.preprocessing import StandardScaler
from sklearn.ensemble import RandomForestClassifier
from sklearn.pipeline import Pipeline
from sklearn.metrics import classification_report, accuracy_score

# ── 1. LOAD DATA ──────────────────────────────────────────
CSV_FILE = "gesture_data.csv"
MODEL_FILE = "gesture_pipeline.pkl"

print(f"Loading data from {CSV_FILE}...")
try:
    df = pd.read_csv(CSV_FILE, header=None)
except Exception as e:
    print(f"Error loading CSV: {e}")
    exit()

# Features: 5 Flex + 3 Accelerometer (columns 0 through 7)
X = df.iloc[:, 0:8].values   
# Label: The 9th column (index 8)
y = df.iloc[:, 8].to_numpy(dtype=str)

print(f"Total samples: {len(df)}")
print("Class distribution:")
print(df[8].value_counts())

# ── 2. BUILD PIPELINE ─────────────────────────────────────
# We bundle the Scaler and Model together. 
# This ensures scaling is always applied correctly to new data (including negative tilt).
pipeline = Pipeline([
    ('scaler', StandardScaler()),
    ('clf', RandomForestClassifier(random_state=42))
])

# ── 3. HYPERPARAMETER TUNING ──────────────────────────────
# Search for the best settings automatically
param_grid = {
    'clf__n_estimators': [100, 200, 300],
    'clf__max_depth': [10, 20, None],
    'clf__min_samples_split': [2, 5],
    'clf__criterion': ['gini', 'entropy']
}

print("\nStarting Hyperparameter Tuning (Grid Search)...")
cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
grid_search = GridSearchCV(pipeline, param_grid, cv=cv, n_jobs=-1, verbose=1)
grid_search.fit(X, y)

best_pipeline = grid_search.best_estimator_
print(f"Best Parameters: {grid_search.best_params_}")

# ── 4. EVALUATION ─────────────────────────────────────────
# Estimate how well it will perform on unseen data
scores = cross_val_score(best_pipeline, X, y, cv=cv)
print(f"\nCross-Validation Accuracy: {scores.mean()*100:.2f}% (± {scores.std()*100:.2f}%)")

X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
best_pipeline.fit(X_train, y_train)
y_pred = best_pipeline.predict(X_test)

print("\nDetailed Classification Report:")
print(classification_report(y_test, y_pred))

# ── 5. SAVE MODEL ─────────────────────────────────────────
print(f"Saving combined pipeline to {MODEL_FILE}...")
joblib.dump(best_pipeline, MODEL_FILE)
print("Done! Now update your prediction code to load this file.")
