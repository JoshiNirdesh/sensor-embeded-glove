import serial
import csv
import time
import sys


def is_float(value):
    try:
        float(value)
        return True
    except ValueError:
        return False

print("Connecting to Serial Port...")
try:
    ser = serial.Serial('/dev/cu.usbserial-1110', 9600, timeout=1)  # Change this to your actual port (run: ls /dev/cu.* to find it)
    time.sleep(2)  # wait for arduino to reset
    ser.reset_input_buffer()  # clear stale buffer
except Exception as e:
    print(f"Error connecting to COM5: {e}")
    sys.exit()

print("\n--- SYSTEM CALIBRATION ---")
print("[!] Calibrating Accelerometer...")
print("Please hold your hand flat and perfectly still in a 'neutral' position.")
print("Starting in 3 seconds...")
time.sleep(3) 

print("Calibrating now... Please wait.")
base_ax, base_ay, base_az = 0.0, 0.0, 0.0
calib_count = 0
ser.reset_input_buffer()

while calib_count < 30:
    line = ser.readline().decode('utf-8', errors='ignore').strip()
    if not line: continue
    values = line.split(",")
    if len(values) == 8 and all(is_float(v.strip()) for v in values):
        base_ax += float(values[5])
        base_ay += float(values[6])
        base_az += float(values[7])
        calib_count += 1

base_ax /= 30.0
base_ay /= 30.0
base_az /= 30.0
print(f"Calibration Complete! Offsets -> X: {base_ax:.1f}, Y: {base_ay:.1f}, Z: {base_az:.1f}")


filename = "gesture_data.csv"

while True:
    print("\n=======================================================")
    gesture_label = input("Enter gesture label to record (or type 'exit' to quit): ").strip()
    
    if gesture_label.lower() == 'exit':
        print("\nExiting data collection. Goodbye!")
        sys.exit()
        
    if not gesture_label:
        continue

    REQUIRED_FRAMES = 1200

    input(f"\n[?] Get ready to record '{gesture_label}' ({REQUIRED_FRAMES} frames required). Press ENTER when your hand is ready...")
    
    print(f"\n---> START RECORDING '{gesture_label}' NOW <---")
    print(f">>> Will automatically stop after {REQUIRED_FRAMES} frames. Hold your gesture steady! <<<")
    
    # Flush buffer so we don't read old data from when we were waiting
    ser.reset_input_buffer()
    
    record_count = 0
    with open(filename, "a", newline="") as f:
        writer = csv.writer(f)
        
        while record_count < REQUIRED_FRAMES:
            line = ser.readline().decode('utf-8', errors='ignore').strip()
            if not line: continue
            
            values = line.split(",")

            if len(values) == 8 and all(is_float(v.strip()) for v in values):
                # Convert to floats and offset against baseline so it remains 0-centered
                row = [
                    float(values[0]), float(values[1]), float(values[2]), float(values[3]), float(values[4]),
                    round(float(values[5]) - base_ax, 1),
                    round(float(values[6]) - base_ay, 1),
                    round(float(values[7]) - base_az, 1),
                    gesture_label
                ]
                writer.writerow(row)
                record_count += 1
                
                # Show progress
                if record_count % 10 == 0:
                    print(f"Recording... {record_count}/{REQUIRED_FRAMES} frames saved", end="\r")
    
    print(f"\n[✓] Done! Recorded exactly {REQUIRED_FRAMES} frames for '{gesture_label}'.")

    time.sleep(1) # Small pause before the loop restarts
