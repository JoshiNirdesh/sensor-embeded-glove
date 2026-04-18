import serial
import joblib
import numpy as np
import time
import subprocess
import collections

# ── CONFIG ──────────────────────────────────────────────
PORT = '/dev/cu.usbserial-110'
BAUD = 9600
MODEL_FILE = "gesture_pipeline.pkl"
REPEAT_DELAY = 3.0       # Seconds before repeating the same gesture

START_GESTURE = "start"  # Gesture that turns ON  voice
END_GESTURE   = "end"    # Gesture that turns OFF voice
NEUTRAL_GESTURE = "open" # Default resting gesture that produces no sound
# ────────────────────────────────────────────────────────

def is_float(value):
    try:
        float(value)
        return True
    except ValueError:
        return False

def speak(text):
    """Speaks text using macOS 'say' command in the background (non-blocking)."""
    # Clean text to prevent shell injection (though gestures are usually simple words)
    safe_text = text.replace('"', '').replace("'", "").strip()
    if not safe_text:
        return
    print(f"🔊 SPEAKING: {safe_text}")
    subprocess.Popen(['say', safe_text])

print(f"\n{'='*50}")
print("🧠 NEXUS GLOVE PREDICTION SYSTEM")
print(f"{'='*50}")

print(f"[*] Loading model pipeline from {MODEL_FILE}...")
try:
    pipeline = joblib.load(MODEL_FILE)
    print("✅ Model loaded successfully.")
except Exception as e:
    print(f"❌ Error loading model: {e}")
    exit()

print(f"[*] Connecting to glove on {PORT}...")
try:
    ser = serial.Serial(PORT, BAUD, timeout=1)
    time.sleep(2) 
    ser.reset_input_buffer()
    print("✅ Serial connection established.")
except Exception as e:
    print(f"❌ Serial Error: {e}")
    print("   Please check your USB connection and Port name.")
    exit()

last_spoken_gesture = None
last_spoken_time = 0
recent_predictions = []

voice_active = False # The speaker starts OFF 

print("\n[!] Calibrating Accelerometer...")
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
print(f"🎯 Calibration Complete! Offsets -> X: {base_ax:.1f}, Y: {base_ay:.1f}, Z: {base_az:.1f}")

print("\n" + "!" * 50)
print(">>> SYSTEM IS CURRENTLY MUTED <<<")
print(">>> PERFORM 'START' GESTURE TO ACTIVATE VOICE <<<")
print("!" * 50 + "\n")

try:
    while True:
        try:
            # FIX: Prevent serial backlog. If more than 3-4 frames are queued, drop them!
            if ser.in_waiting > 100:
                ser.reset_input_buffer()
                ser.readline()  # Discard partial line
                
            line = ser.readline().decode('utf-8', errors='ignore').strip()
            if not line: continue
                
            values = line.split(",")

            # ACCELEROMETER FIX: Ensure length 8 and parse as continuous floating points
            if len(values) == 8 and all(is_float(v.strip()) for v in values):
                # Apply the baseline calibration dynamically
                ax = round(float(values[5]) - base_ax, 1)
                ay = round(float(values[6]) - base_ay, 1)
                az = round(float(values[7]) - base_az, 1)
                
                data = np.array([float(values[0]), float(values[1]), float(values[2]), float(values[3]), float(values[4]), ax, ay, az]).reshape(1, -1)
                prediction = pipeline.predict(data)[0]

                # 1. Stability Filter: Majority Vote (Sliding Window)
                recent_predictions.append(prediction)
                if len(recent_predictions) > 15:
                    recent_predictions.pop(0)

                # Wait until we have a full buffer of 15 frames
                if len(recent_predictions) < 15:
                    continue
                
                # Check if at least 12 out of 15 frames agree on the same gesture
                votes = collections.Counter(recent_predictions)
                top_gesture, top_count = votes.most_common(1)[0]

                if top_count >= 12:
                    prediction = top_gesture # Lock it in!
                else:
                    continue # Hand is transitioning/noisy, ignore.
                    
                if prediction == START_GESTURE and not voice_active:
                    voice_active = True
                    print("\n" + "+" * 40)
                    print("🔊 VOICE SYSTEM ACTIVATED")
                    print("+" * 40 + "\n")
                    speak("System activated")
                    last_spoken_gesture = prediction  # prevent instant repeat
                    last_spoken_time = time.time()
                    continue
                    
                elif prediction == END_GESTURE and voice_active:
                    voice_active = False
                    print("\n" + "-" * 40)
                    print("🔇 VOICE SYSTEM MUTED")
                    print("-" * 40 + "\n")
                    speak("System deactivated")
                    last_spoken_gesture = prediction
                    last_spoken_time = time.time()
                    continue
                
                # 2. Normal Speaking Logic
                if voice_active and prediction not in [START_GESTURE, END_GESTURE]:
                    if prediction == NEUTRAL_GESTURE:
                        # Resting state, do not speak. Reset state so next action speaks immediately.
                        last_spoken_gesture = NEUTRAL_GESTURE
                        continue

                    current_time = time.time()
                    time_since_last = current_time - last_spoken_time
                    
                    if (prediction != last_spoken_gesture) or (time_since_last > REPEAT_DELAY):
                        speak(prediction)
                        last_spoken_gesture = prediction
                        last_spoken_time = current_time

        except Exception:
            continue

except KeyboardInterrupt:
    print("\nStopped by user.")
finally:
    ser.close()
