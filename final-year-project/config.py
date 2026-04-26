"""
Central Configuration for Nexus Glove System
"""

# --- Serial Connection ---
SERIAL_BAUD = 9600
# Possible names for Arduino serial ports on Mac/Linux/Windows
PORT_SEARCH_KEYWORDS = ["usb", "serial", "ch340", "cp210x", "arduino", "ttyUSB", "ttyACM"]

# --- ML Model ---
MODEL_FILE = "gesture_pipeline.pkl"
LABEL_ENCODER_FILE = "label_encoder.pkl"
CONFIDENCE_THRESHOLD = 0.95  # Increased to 0.95 to prevent false positives
STABILITY_WINDOW = 25        # Increased window for better stability
STABILITY_THRESHOLD = 20     # Require 20/25 frames to be consistent

# --- Interface ---
REPEAT_DELAY = 3.0           # Seconds before repeating the same gesture
VOICE_ACTIVE_START = True    # Should voice be active on startup?
START_GESTURE = "start"
END_GESTURE   = "end"
NEUTRAL_GESTURE = "open"

# --- Calibration ---
CALIBRATION_SAMPLES = 30
EMA_ALPHA = 0.3              # Smoothing factor (0=no change, 1=no smoothing)
