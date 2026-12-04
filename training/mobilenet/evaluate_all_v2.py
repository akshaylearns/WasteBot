"""
Full evaluation script for the improved MobileNetV2 waste classifier (v2).
Evaluates both the Keras model and the TFLite FP32 model.
Outputs: evaluation_metrics_v2.json, confusion_matrix_v2.png
"""

import os
import json
import numpy as np
import tensorflow as tf
from tensorflow.keras.models import load_model
from tensorflow.keras.preprocessing.image import ImageDataGenerator
from sklearn.metrics import (
    classification_report, confusion_matrix, ConfusionMatrixDisplay
)
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from tqdm import tqdm

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
TRAIN_DIR   = os.path.join(BASE_DIR, "Dataset", "train")
VALID_DIR   = os.path.join(BASE_DIR, "Dataset", "valid")
TEST_DIR    = os.path.join(BASE_DIR, "Dataset", "test")
KERAS_PATH  = os.path.join(BASE_DIR, "waste_classifier_v2.keras")
TFLITE_PATH = os.path.join(BASE_DIR, "waste_classifier_v2_fp32.tflite")
METRICS_OUT = os.path.join(BASE_DIR, "evaluation_metrics_v2.json")
CM_PNG      = os.path.join(BASE_DIR, "confusion_matrix_v2.png")

IMG_SIZE   = (224, 224)
BATCH_SIZE = 32
CLASSES    = ["Metal", "Paper", "Plastic"]

# ---------------------------------------------------------------------------
# Data loaders (no augmentation, only rescale)
# ---------------------------------------------------------------------------
datagen = ImageDataGenerator(rescale=1.0 / 255)

def make_gen(directory, shuffle=False):
    return datagen.flow_from_directory(
        directory,
        target_size=IMG_SIZE,
        batch_size=BATCH_SIZE,
        class_mode="categorical",
        classes=CLASSES,
        shuffle=shuffle
    )

print("Loading datasets...")
train_gen = make_gen(TRAIN_DIR)
valid_gen = make_gen(VALID_DIR)
test_gen  = make_gen(TEST_DIR)

# ---------------------------------------------------------------------------
# Load Keras model
# ---------------------------------------------------------------------------
print(f"\nLoading Keras model from {KERAS_PATH} ...")
model = load_model(KERAS_PATH)

# ---------------------------------------------------------------------------
# Keras model evaluation
# ---------------------------------------------------------------------------
print("\n--- Keras Model Evaluation ---")

train_loss, train_acc = model.evaluate(train_gen, verbose=0)
print(f"  Training   Accuracy : {train_acc * 100:.2f}%   Loss: {train_loss:.4f}")

valid_loss, valid_acc = model.evaluate(valid_gen, verbose=0)
print(f"  Validation Accuracy : {valid_acc * 100:.2f}%   Loss: {valid_loss:.4f}")

test_loss, test_acc = model.evaluate(test_gen, verbose=0)
print(f"  Test       Accuracy : {test_acc * 100:.2f}%   Loss: {test_loss:.4f}")

# Detailed predictions for classification report
test_gen.reset()
y_pred_probs = model.predict(test_gen, verbose=0)
y_pred_keras = np.argmax(y_pred_probs, axis=1)
y_true       = test_gen.classes

print("\n  Classification Report (Keras — Test Set):")
report_keras = classification_report(
    y_true, y_pred_keras, target_names=CLASSES, output_dict=True
)
print(classification_report(y_true, y_pred_keras, target_names=CLASSES))

cm_keras = confusion_matrix(y_true, y_pred_keras)
print("  Confusion Matrix (Keras):")
print(cm_keras)

# ---------------------------------------------------------------------------
# TFLite FP32 evaluation
# ---------------------------------------------------------------------------
print(f"\n--- TFLite FP32 Evaluation ({TFLITE_PATH}) ---")
interpreter = tf.lite.Interpreter(model_path=TFLITE_PATH)
interpreter.allocate_tensors()
inp_idx = interpreter.get_input_details()[0]["index"]
out_idx = interpreter.get_output_details()[0]["index"]

def evaluate_tflite(gen):
    gen.reset()
    preds = []
    total = gen.samples
    n_batches = int(np.ceil(total / BATCH_SIZE))
    for _ in tqdm(range(n_batches), desc="TFLite inference", unit="batch"):
        imgs, _ = next(gen)
        for i in range(len(imgs)):
            inp = np.expand_dims(imgs[i], axis=0).astype(np.float32)
            interpreter.set_tensor(inp_idx, inp)
            interpreter.invoke()
            out = interpreter.get_tensor(out_idx)
            preds.append(int(np.argmax(out)))
    return np.array(preds[:total])

y_pred_tflite = evaluate_tflite(test_gen)
tflite_test_acc = float(np.mean(y_pred_tflite == y_true))
print(f"\n  TFLite Test Accuracy: {tflite_test_acc * 100:.2f}%")

report_tflite = classification_report(
    y_true, y_pred_tflite, target_names=CLASSES, output_dict=True
)
print("\n  Classification Report (TFLite — Test Set):")
print(classification_report(y_true, y_pred_tflite, target_names=CLASSES))

cm_tflite = confusion_matrix(y_true, y_pred_tflite)
print("  Confusion Matrix (TFLite):")
print(cm_tflite)

# ---------------------------------------------------------------------------
# Save confusion matrix figure (TFLite — deployed model)
# ---------------------------------------------------------------------------
fig, axes = plt.subplots(1, 2, figsize=(13, 5))

for ax, cm, title in zip(
    axes,
    [cm_keras, cm_tflite],
    ["Keras Model Confusion Matrix", "TFLite FP32 Confusion Matrix"]
):
    disp = ConfusionMatrixDisplay(confusion_matrix=cm, display_labels=CLASSES)
    disp.plot(ax=ax, colorbar=False, cmap="Blues")
    ax.set_title(title, fontsize=12, fontweight="bold")

plt.tight_layout()
plt.savefig(CM_PNG, dpi=150, bbox_inches="tight")
plt.close()
print(f"\nSaved confusion matrix -> {CM_PNG}")

# ---------------------------------------------------------------------------
# Save all metrics to JSON
# ---------------------------------------------------------------------------
metrics = {
    "keras_model": {
        "train_accuracy":      round(float(train_acc), 6),
        "train_loss":          round(float(train_loss), 6),
        "val_accuracy":        round(float(valid_acc), 6),
        "val_loss":            round(float(valid_loss), 6),
        "test_accuracy":       round(float(test_acc), 6),
        "test_loss":           round(float(test_loss), 6),
        "classification_report": report_keras,
        "confusion_matrix":      cm_keras.tolist()
    },
    "tflite_fp32_model": {
        "test_accuracy":         round(tflite_test_acc, 6),
        "classification_report": report_tflite,
        "confusion_matrix":      cm_tflite.tolist()
    }
}

with open(METRICS_OUT, "w") as f:
    json.dump(metrics, f, indent=4)

print(f"Saved all metrics -> {METRICS_OUT}")

# ---------------------------------------------------------------------------
# Summary table
# ---------------------------------------------------------------------------
print("\n" + "="*55)
print("  SUMMARY")
print("="*55)
print(f"  Train       Accuracy (Keras)  : {train_acc*100:.2f}%")
print(f"  Validation  Accuracy (Keras)  : {valid_acc*100:.2f}%")
print(f"  Test        Accuracy (Keras)  : {test_acc*100:.2f}%")
print(f"  Test        Accuracy (TFLite) : {tflite_test_acc*100:.2f}%")
for cls in CLASSES:
    r = report_tflite.get(cls, {})
    print(f"  {cls:8s}  P={r.get('precision',0):.2f}  "
          f"R={r.get('recall',0):.2f}  F1={r.get('f1-score',0):.2f}")
print("="*55)
print("\n✅ Evaluation complete!")
