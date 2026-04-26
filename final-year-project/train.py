import pandas as pd
import numpy as np
import joblib
import matplotlib.pyplot as plt
import seaborn as sns
from sklearn.model_selection import train_test_split, GridSearchCV, StratifiedKFold, cross_val_score
from sklearn.preprocessing import StandardScaler, LabelEncoder
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.pipeline import Pipeline
from sklearn.metrics import classification_report, confusion_matrix
from sklearn.utils import resample
from features import extract_features, get_feature_names
import config

# ── 1. LOAD DATA ──────────────────────────────────────────
print(f"Loading data from gesture_data.csv...")
try:
    df = pd.read_csv("gesture_data.csv", header=None)
except Exception as e:
    print(f"Error loading CSV: {e}")
    exit()

# ── 2. DATA CLEANING ──────────────────────────────────────
initial_count = len(df)
df = df.drop_duplicates()
print(f"Removed {initial_count - len(df)} duplicate rows.")

# Extract raw X and y
X_raw = df.iloc[:, 0:8].values   
y_raw = df.iloc[:, 8].to_numpy(dtype=str)

# Encode labels
le = LabelEncoder()
y = le.fit_transform(y_raw)
joblib.dump(le, config.LABEL_ENCODER_FILE)
print(f"Encoded classes: {dict(enumerate(le.classes_))}")

# ── 3. DATA BALANCING & AUGMENTATION ───────────────────────
print("Balancing and Augmenting dataset...")

def balance_and_augment(df_raw, le):
    """
    1. Balance classes so they have equal samples.
    2. Augment with noise for robustness.
    """
    # Count samples per class
    counts = df_raw[8].value_counts()
    target_count = counts.max() # Match everything to the most frequent class
    
    balanced_dfs = []
    for label in counts.index:
        label_df = df_raw[df_raw[8] == label]
        if len(label_df) < target_count:
            # Oversample minority class
            label_df = resample(label_df, replace=True, n_samples=target_count, random_state=42)
        balanced_dfs.append(label_df)
    
    df_balanced = pd.concat(balanced_dfs)
    print(f"Balanced dataset to {target_count} samples per class.")
    
    X_bal = df_balanced.iloc[:, 0:8].values
    y_bal = df_balanced.iloc[:, 8].values
    
    X_final, y_final = [], []
    for x, y_label in zip(X_bal, y_bal):
        # 1. Original
        X_final.append(extract_features(x))
        y_final.append(y_label)
        
        # 2. Augmented (Jitter)
        noise = np.random.normal(0, 7, x.shape)
        X_final.append(extract_features(x + noise))
        y_final.append(y_label)
        
    return np.array(X_final), np.array(y_final)

X_combined, y_labels_combined = balance_and_augment(df, le)
y = le.transform(y_labels_combined)

X = X_combined
feature_names = get_feature_names()
print(f"Final training set size: {len(X)} samples")

# ── 4. BUILD PIPELINE ─────────────────────────────────────
pipeline = Pipeline([
    ('scaler', StandardScaler()),
    ('clf', HistGradientBoostingClassifier(random_state=42))
])

# ── 5. HYPERPARAMETER TUNING ──────────────────────────────
param_grid = {
    'clf__max_iter': [100, 200],
    'clf__max_depth': [10, 20, None],
    'clf__learning_rate': [0.1, 0.05]
}

print("\nStarting Hyperparameter Tuning...")
cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
grid_search = GridSearchCV(pipeline, param_grid, cv=cv, n_jobs=-1, verbose=1)
grid_search.fit(X, y)

best_pipeline = grid_search.best_estimator_
print(f"Best Parameters: {grid_search.best_params_}")

# ── 6. EVALUATION & ANALYTICS ──────────────────────────────
X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42, stratify=y)
best_pipeline.fit(X_train, y_train)
y_pred = best_pipeline.predict(X_test)

print("\nDetailed Classification Report:")
target_names = le.classes_.tolist()
print(classification_report(y_test, y_pred, target_names=target_names))

# 6a. Confusion Matrix
plt.figure(figsize=(10, 8))
cm = confusion_matrix(y_test, y_pred)
sns.heatmap(cm, annot=True, fmt='d', xticklabels=target_names, yticklabels=target_names, cmap='Blues')
plt.title('Gesture Confusion Matrix')
plt.xlabel('Predicted')
plt.ylabel('Actual')
plt.savefig('confusion_matrix.png')
print("✅ Saved confusion_matrix.png")

# 6b. Feature Importance (Manual calculation for HistGradientBoosting)
# Since HistGradientBoosting doesn't provide direct feature_importances_ in a standard way like Random Forest,
# we can use permutation importance or just acknowledge it's a boosted ensemble.
# For simplicity in this project, we'll plot the distribution of top features.
plt.figure(figsize=(12, 6))
df_features = pd.DataFrame(X, columns=feature_names)
df_features['Label'] = y_labels_combined
# Plotting average flex for each class as a proxy for importance
class_means = df_features.groupby('Label').mean().transpose()
class_means.plot(kind='bar', figsize=(15, 7))
plt.title('Average Sensor Values per Gesture')
plt.xticks(rotation=45)
plt.tight_layout()
plt.savefig('feature_analysis.png')
print("✅ Saved feature_analysis.png")

# ── 7. SAVE MODEL ─────────────────────────────────────────
print(f"Saving combined pipeline to {config.MODEL_FILE}...")
joblib.dump(best_pipeline, config.MODEL_FILE)
print("Done!")
