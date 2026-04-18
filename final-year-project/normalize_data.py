import pandas as pd
import numpy as np

CSV_FILE = "gesture_data.csv"
BACKUP_FILE = "gesture_data_backup.csv"

def main():
    print(f"Loading data from {CSV_FILE}...")
    try:
        # on_bad_lines='skip' to avoid the tokenizing error we saw earlier
        df = pd.read_csv(CSV_FILE, header=None, on_bad_lines='skip')
        df.to_csv(BACKUP_FILE, index=False, header=False)
        print(f"Created backup at {BACKUP_FILE}")
    except Exception as e:
        print(f"Error loading CSV: {e}")
        return

    # Find the 'open' rows. We assume 'open' represents the neutral baseline.
    open_rows = df[df[8] == 'open']
    if len(open_rows) == 0:
        print("Could not find any 'open' gestures to use as a baseline! Aborting.")
        return

    # Calculate the average AccX(col 5), AccY(col 6), AccZ(col 7) for 'open'
    base_ax = open_rows[5].mean()
    base_ay = open_rows[6].mean()
    base_az = open_rows[7].mean()

    print(f"\nCalculated Home Baseline (from 'open' gesture):")
    print(f"AccX Offset: {base_ax:.2f}")
    print(f"AccY Offset: {base_ay:.2f}")
    print(f"AccZ Offset: {base_az:.2f}")

    # Subtract baseline from all accelerometer columns
    # We round to 1 decimal place to keep it nicely formatted
    df[5] = (df[5] - base_ax).round(1)
    df[6] = (df[6] - base_ay).round(1)
    df[7] = (df[7] - base_az).round(1)

    # Save it back
    print(f"\nOverwriting {CSV_FILE} with properly centered data...")
    df.to_csv(CSV_FILE, index=False, header=False)
    
    print("Done! You can now proudly run `python train.py` to train your new centered model.")

if __name__ == "__main__":
    main()
