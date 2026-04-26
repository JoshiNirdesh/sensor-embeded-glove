# Nexus Glove: Deep Learning Edition 🧠

Welcome to the **Full-Fledged Neural Network** version of the Nexus Glove gesture recognition system.

## 🚀 What's New?
This version replaces the traditional tree-based algorithm (Random Forest/Gradient Boosting) with a **Multi-Layer Perceptron (MLP)** Neural Network.

### Key Advantages:
1. **Higher Precision**: Better at distinguishing between subtle finger movements.
2. **Smooth Probabilities**: Provides more reliable confidence scores, reducing "ghost" predictions.
3. **Advanced Architecture**: Uses a multi-layered brain (64 -> 32 neurons) with ReLU activation and L2 regularization to prevent overfitting.
4. **Auto-Convergence**: Implements early stopping and validation splitting to ensure the model stops training at the peak of its accuracy.

## 🛠️ How to Use

### 0. Install Dependencies
First, install the required Python libraries:
```bash
pip install -r requirements.txt
```

### 1. Training the Neural Network
Ensure your `gesture_data.csv` is in this folder, then run:
```bash
python train.py
```
This will:
- Clean and augment your data with synthetic noise (improving robustness).
- Run a **Grid Search** to find the optimal layer sizes and learning rates.
- Save the `gesture_pipeline.pkl` and a `confusion_matrix_nn.png` report.

### 2. Live Prediction
Connect your glove and run:
```bash
python predict.py
```
The predictor will automatically use the new Neural Network model.

## 📊 File Structure
- `train.py`: The new deep learning training pipeline.
- `predict.py`: Real-time inference script (fully compatible).
- `features.py`: Feature extraction logic (13 features per frame).
- `config.py`: System thresholds and settings.
- `gesture_data.csv`: Your raw sensor training data.

---
**Prepared for Final Year Project Presentation.**
