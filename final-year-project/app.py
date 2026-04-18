import serial
import time
import threading
import joblib
import numpy as np
import collections
import subprocess
import os
import csv
from flask import Flask, jsonify, request
from flask_cors import CORS

app = Flask(__name__)
CORS(app)  # Allow frontend requests

# =========================
# CONFIG
# =========================
SERIAL_PORT = "/dev/cu.usbserial-1110"  # Adjust if necessary
BAUD_RATE = 9600
MODEL_FILE = "gesture_pipeline.pkl"
CSV_FILE = "gesture_data.csv"
STABILITY_WINDOW = 15  # Buffer for majority vote
VOTE_THRESHOLD = 12    # Min frames to agree

# Global State
latest_data = {
    "flex": [0, 0, 0, 0, 0],
    "acc": [0, 0, 0],
    "gesture": "Idle",
    "confidence": 0.0,
    "status": "disconnected"
}

# Calibration Offsets
offsets = {"ax": 0.0, "ay": 0.0, "az": 0.0}
pipeline = None
recent_predictions = collections.deque(maxlen=STABILITY_WINDOW)

def load_model():
    global pipeline
    try:
        pipeline = joblib.load(MODEL_FILE)
        print(f"✅ Model loaded from {MODEL_FILE}")
    except Exception as e:
        print(f"❌ Error loading model: {e}")

def calibrate(ser):
    global offsets
    print("⏳ Calibrating... hold steady.")
    count = 0
    ax_sum, ay_sum, az_sum = 0, 0, 0
    while count < 30:
        line = ser.readline().decode('utf-8', errors='ignore').strip()
        parts = line.split(',')
        if len(parts) == 8:
            try:
                ax_sum += float(parts[5])
                ay_sum += float(parts[6])
                az_sum += float(parts[7])
                count += 1
            except ValueError:
                continue
    offsets["ax"] = ax_sum / 30.0
    offsets["ay"] = ay_sum / 30.0
    offsets["az"] = az_sum / 30.0
    print(f"🎯 Calibration Complete: {offsets}")

def read_serial_loop():
    global latest_data, pipeline
    
    ser = None
    while True:
        try:
            if ser is None or not ser.is_open:
                print(f"🔄 Connecting to {SERIAL_PORT}...")
                ser = serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=1)
                time.sleep(2)
                calibrate(ser)
                latest_data["status"] = "connected"

            # Prevent backlog
            if ser.in_waiting > 100:
                ser.reset_input_buffer()
            
            line = ser.readline().decode('utf-8', errors='ignore').strip()
            if not line:
                continue

            parts = line.split(',')
            if len(parts) != 8:
                continue

            # Parse readings
            vals = [float(x.strip()) for x in parts]
            flex = vals[0:5]
            
            # Apply calibration
            ax = round(vals[5] - offsets["ax"], 2)
            ay = round(vals[6] - offsets["ay"], 2)
            az = round(vals[7] - offsets["az"], 2)
            acc = [ax, ay, az]

            # Prepare for inference
            if pipeline:
                sample = np.array(flex + acc).reshape(1, -1)
                
                # Get probabilities for confidence
                probs = pipeline.predict_proba(sample)[0]
                best_idx = np.argmax(probs)
                confidence = float(probs[best_idx])
                raw_prediction = pipeline.classes_[best_idx]

                # Stability Filtering
                recent_predictions.append(raw_prediction)
                
                if len(recent_predictions) == STABILITY_WINDOW:
                    votes = collections.Counter(recent_predictions)
                    top_gesture, top_count = votes.most_common(1)[0]
                    
                    if top_count >= VOTE_THRESHOLD:
                        latest_data["gesture"] = top_gesture
                        latest_data["confidence"] = confidence
                    else:
                        # Keep previous or set to transition state
                        pass 

            latest_data["flex"] = flex
            latest_data["acc"] = acc
            latest_data["status"] = "connected"

        except Exception as e:
            print(f"⚠️ Read Error: {e}")
            latest_data["status"] = "disconnected"
            if ser:
                ser.close()
            ser = None
            time.sleep(2)

@app.route("/predict", methods=["GET"])
def get_predict():
    return jsonify(latest_data)

@app.route("/train", methods=["POST"])
def save_samples():
    try:
        data = request.json
        samples = data.get('samples', [])
        
        if not samples:
            return jsonify({"error": "No samples Provided"}), 400
            
        with open(CSV_FILE, mode='a', newline='') as f:
            writer = csv.writer(f)
            for s in samples:
                # Format: f1, f2, f3, f4, f5, ax, ay, az, label
                row = s['flex'] + s['acc'] + [s['label']]
                writer.writerow(row)
                
        return jsonify({"message": f"Successfully saved {len(samples)} samples to {CSV_FILE}"})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/retrain", methods=["POST"])
def retrain():
    try:
        print("🧠 Retraining model...")
        # Run train.py and wait for it to finish
        result = subprocess.run(["python3", "train.py"], capture_output=True, text=True)
        
        if result.returncode == 0:
            load_model() # Reload the new model
            return jsonify({"message": "Model retrained and reloaded successfully!"})
        else:
            return jsonify({"error": "Training failed", "details": result.stderr}), 500
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/health")
def health():
    return jsonify({"status": latest_data["status"]})

if __name__ == "__main__":
    load_model()
    thread = threading.Thread(target=read_serial_loop, daemon=True)
    thread.start()
    print("🚀 API Backend running on http://localhost:5001")
    app.run(port=5001, debug=False, use_reloader=False)