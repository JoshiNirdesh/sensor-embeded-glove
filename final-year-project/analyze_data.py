import pandas as pd
import numpy as np

# Load data
try:
    df = pd.read_csv('gesture_data.csv', header=None, on_bad_lines='skip')
except Exception as e:
    print(f"Error reading CSV: {e}")
    exit()

# Filter for 'am' and 'are'
am_data = df[df[8] == 'am'].copy()
are_data = df[df[8] == 'are'].copy()

# Features
features = ['Flex1', 'Flex2', 'Flex3', 'Flex4', 'Flex5', 'AccX', 'AccY', 'AccZ']
am_data.columns = features + ['Label']
are_data.columns = features + ['Label']

print("=== AM Data Statistics ===")
print(am_data[features].describe().loc[['mean', 'std', 'min', 'max']])
print("\n=== ARE Data Statistics ===")
print(are_data[features].describe().loc[['mean', 'std', 'min', 'max']])

# Let's see how often they overlap by checking distributions
print("\nDifference in Means (ARE - AM):")
print(are_data[features].mean() - am_data[features].mean())

# Also let's check class sizes
print(f"\nTotal 'am' samples: {len(am_data)}")
print(f"Total 'are' samples: {len(are_data)}")
