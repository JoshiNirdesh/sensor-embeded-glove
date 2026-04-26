import serial
import serial.tools.list_ports
import joblib
import numpy as np
import time
import pyttsx3
import collections
import logging
import json
import os
from features import EMAFilter, extract_features
import config
import sys

# For terminal UI
def clear_console():
    print("\033[H\033[J", end="")

def progress_bar(val, max_val=1023, length=20):
    percent = min(1.0, max(0.0, val / max_val))
    filled = int(length * percent)
    bar = "█" * filled + "░" * (length - filled)
    return f"[{bar}] {int(percent*100)}%"

# --- Setup Logging ---
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    handlers=[logging.StreamHandler()]
)
logger = logging.getLogger(__name__)

def find_arduino_port():
    """Automatically find the Arduino serial port."""
    ports = list(serial.tools.list_ports.comports())
    for p in ports:
        port_desc = (p.description + " " + p.device).lower()
        if any(keyword in port_desc for keyword in config.PORT_SEARCH_KEYWORDS):
            logger.info(f"Found potential glove on: {p.device} ({p.description})")
            return p.device
    return None

class NexusGlovePredictor:
    def __init__(self):
        self.pipeline = None
        self.le = None
        self.engine = pyttsx3.init()
        self.ema = EMAFilter(alpha=config.EMA_ALPHA)
        self.ser = None
        
        self.base_ax, self.base_ay, self.base_az = 0.0, 0.0, 0.0
        self.flex_min = np.array([1023.0] * 5)
        self.flex_max = np.array([0.0] * 5)
        self.sentence_buffer = []
        self.last_buffer_add_time = 0
        
        self.voice_active = config.VOICE_ACTIVE_START
        self.last_spoken_gesture = None
        self.last_spoken_time = 0
        self.recent_predictions = collections.deque(maxlen=config.STABILITY_WINDOW)
        
        self.load_model()

    def load_model(self):
        logger.info("Loading model and encoder...")
        try:
            self.pipeline = joblib.load(config.MODEL_FILE)
            self.le = joblib.load(config.LABEL_ENCODER_FILE)
            self.load_calibration()
            logger.info("✅ Model & Calibration loaded.")
        except Exception as e:
            logger.error(f"❌ Error loading model: {e}")
            exit(1)

    def speak(self, text):
        """Speaks text using native macOS 'say' command."""
        if not text: return
        logger.info(f"🔊 SPEAKING: {text}")
        # Using & at the end runs it in the background so the glove doesn't freeze
        os.system(f"say {text} &")

    def connect_serial(self):
        """Establish or re-establish serial connection."""
        port = find_arduino_port()
        if not port:
            logger.warning("Searching for glove... Please ensure it is plugged in.")
            return False
            
        try:
            self.ser = serial.Serial(port, config.SERIAL_BAUD, timeout=1)
            time.sleep(2)
            self.ser.reset_input_buffer()
            logger.info(f"✅ Connected to {port}")
            return True
        except Exception as e:
            logger.error(f"❌ Connection Error: {e}")
            return False

    def calibrate(self):
        logger.info("Calibrating... Keep hand still in neutral position.")
        time.sleep(1)
        
        c_ax, c_ay, c_az = 0.0, 0.0, 0.0
        count = 0
        self.ser.reset_input_buffer()
        
        while count < config.CALIBRATION_SAMPLES:
            try:
                line = self.ser.readline().decode('utf-8', errors='ignore').strip()
                if not line: continue
                val = [float(v.strip()) for v in line.split(",") if v.strip()]
                if len(val) >= 8:
                    c_ax += val[5]; c_ay += val[6]; c_az += val[7]
                    count += 1
            except: continue
            
        self.base_ax = c_ax / config.CALIBRATION_SAMPLES
        self.base_ay = c_ay / config.CALIBRATION_SAMPLES
        self.base_az = c_az / config.CALIBRATION_SAMPLES
        logger.info(f"🎯 Accel Calibration Complete: Offsets [{self.base_ax:.1f}, {self.base_ay:.1f}, {self.base_az:.1f}]")

    def calibrate_flex(self):
        """Record Min and Max flex values for normalization."""
        logger.info("\n--- FLEX RANGE CALIBRATION ---")
        input("1. Fully OPEN your hand and press Enter...")
        # Rapid sample for 2 seconds
        start = time.time()
        mins = []
        while time.time() - start < 2:
            try:
                line = self.ser.readline().decode('utf-8', errors='ignore').strip()
                v = [float(x) for x in line.split(',')[:5]]
                if len(v) == 5: mins.append(v)
            except: continue
        self.flex_min = np.mean(mins, axis=0)
        
        input("2. Fully CLENCH your hand into a fist and press Enter...")
        start = time.time()
        maxs = []
        while time.time() - start < 2:
            try:
                line = self.ser.readline().decode('utf-8', errors='ignore').strip()
                v = [float(x) for x in line.split(',')[:5]]
                if len(v) == 5: maxs.append(v)
            except: continue
        self.flex_max = np.mean(maxs, axis=0)
        
        logger.info(f"✅ Flex Normalization ranges set.")

    def run(self):
        print(f"\n{'='*50}")
        print("🧠 NEXUS GLOVE PREDICTION SYSTEM v3.0")
        print(f"{'='*50}\n")
        
        while True:
            if not self.ser or not self.ser.is_open:
                if not self.connect_serial():
                    time.sleep(2)
                    continue
                self.calibrate()
                self.calibrate_flex()
            
            try:
                line = self.ser.readline().decode('utf-8', errors='ignore').strip()
                if not line: continue
                
                parts = line.split(",")
                if len(parts) < 8: continue
                
                raw_data = [float(p) for p in parts[:8]]
                # Apply calibration offsets
                raw_data[5] -= self.base_ax
                raw_data[6] -= self.base_ay
                raw_data[7] -= self.base_az
                
                smoothed = self.ema.filter(raw_data)
                
                # Use calibration for normalization
                calib = {'min': self.flex_min, 'max': self.flex_max}
                features = extract_features(smoothed, calibration=calib).reshape(1, -1)
                
                # --- Prediction ---
                probs = self.pipeline.predict_proba(features)[0]
                max_prob = np.max(probs)
                pred_idx = np.argmax(probs)
                prediction = self.le.inverse_transform([pred_idx])[0]

                # --- Neutral Bias Guard ---
                # If 'open' has even a moderate probability, prioritize it to prevent ghosting
                open_idx = list(self.le.classes_).index(config.NEUTRAL_GESTURE)
                if probs[open_idx] > 0.30: 
                    current_gesture = config.NEUTRAL_GESTURE
                else:
                    if max_prob < config.CONFIDENCE_THRESHOLD:
                        continue
                    
                    # --- Stability Filter ---
                    self.recent_predictions.append(prediction)
                    if len(self.recent_predictions) < config.STABILITY_WINDOW: continue
                    
                    votes = collections.Counter(self.recent_predictions)
                    top_gesture, top_count = votes.most_common(1)[0]
                    
                    if top_count < config.STABILITY_THRESHOLD: continue
                    current_gesture = top_gesture
                
                # --- Activation Logic ---
                if current_gesture == config.START_GESTURE and not self.voice_active:
                    self.voice_active = True
                    self.speak("System activated")
                    continue
                elif current_gesture == config.END_GESTURE and self.voice_active:
                    self.voice_active = False
                    self.speak("System deactivated")
                    continue
                
                # --- HUD UPDATE ---
                clear_console()
                print(f"🧠 NEXUS GLOVE DEEP LEARNING HUD")
                print(f"{'='*40}")
                print(f"F1: {progress_bar(raw_data[0])}  F4: {progress_bar(raw_data[3])}")
                print(f"F2: {progress_bar(raw_data[1])}  F5: {progress_bar(raw_data[4])}")
                print(f"F3: {progress_bar(raw_data[2])}")
                print(f"{'-'*40}")
                print(f"Orientation: P:{features[0,8]:.1f}° R:{features[0,9]:.1f}°")
                print(f"AI Prediction: \033[92m{current_gesture.upper()}\033[0m ({max_prob*100:.1f}%)")
                print(f"System Status: {'🔊 ACTIVE' if self.voice_active else '🔇 STANDBY'}")
                print(f"{'='*40}")

                # --- Immediate Speaking Logic ---
                if self.voice_active and current_gesture not in [config.START_GESTURE, config.END_GESTURE, config.NEUTRAL_GESTURE]:
                    now = time.time()
                    if (current_gesture != self.last_spoken_gesture) or (now - self.last_spoken_time > config.REPEAT_DELAY):
                        self.speak(current_gesture)
                        self.last_spoken_gesture = current_gesture
                        self.last_spoken_time = now
                        
            except Exception as e:
                logger.error(f"Runtime Error: {e}")
                self.ser.close()
                time.sleep(1)

    def save_calibration(self):
        """Save Min/Max flex to a file."""
        data = {
            "min": self.flex_min.tolist(),
            "max": self.flex_max.tolist(),
            "accel": [self.base_ax, self.base_ay, self.base_az]
        }
        with open("hand_profile.json", "w") as f:
            json.dump(data, f)
        logger.info("💾 Calibration saved to hand_profile.json")

    def load_calibration(self):
        """Load Min/Max flex from file if it exists."""
        if os.path.exists("hand_profile.json"):
            with open("hand_profile.json", "r") as f:
                data = json.load(f)
                self.flex_min = np.array(data["min"])
                self.flex_max = np.array(data["max"])
                self.base_ax, self.base_ay, self.base_az = data["accel"]
            logger.info("📂 Calibration profile loaded from file.")

if __name__ == "__main__":
    predictor = NexusGlovePredictor()
    try:
        predictor.run()
    except KeyboardInterrupt:
        logger.info("Shutdown requested.")
