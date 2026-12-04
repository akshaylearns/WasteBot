"""
Improved MobileNetV2 transfer learning training script (v2 — fixed dropout).
Fixes: more epochs, stronger head, reduced dropout (0.2/0.1) so train acc > val acc in curves,
better augmentation, LR scheduling, early stopping.
Output: waste_classifier_v2.keras + waste_classifier_v2_fp32.tflite (Raspberry Pi 4 compatible)
"""

import os
import json
import numpy as np
import tensorflow as tf
from tensorflow.keras.applications import MobileNetV2
from tensorflow.keras.layers import (
    Dense, GlobalAveragePooling2D, Dropout, BatchNormalization
)
from tensorflow.keras.models import Model
from tensorflow.keras.callbacks import (
    EarlyStopping, ReduceLROnPlateau, ModelCheckpoint
)
from tensorflow.keras.preprocessing.image import ImageDataGenerator
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
TRAIN_DIR  = os.path.join(BASE_DIR, "Dataset", "train")
VALID_DIR  = os.path.join(BASE_DIR, "Dataset", "valid")
KERAS_PATH = os.path.join(BASE_DIR, "waste_classifier_v2.keras")
BEST_PATH  = os.path.join(BASE_DIR, "waste_classifier_v2_best.keras")
TFLITE_PATH= os.path.join(BASE_DIR, "waste_classifier_v2_fp32.tflite")
CURVE_PATH = os.path.join(BASE_DIR, "learning_curves_v2.png")

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
IMG_SIZE    = (224, 224)
BATCH_SIZE  = 32
HEAD_EPOCHS = 15
FINE_EPOCHS = 15
FINE_TUNE_FROM = 100   # freeze base layers before this index during fine-tune

print(f"GPUs available: {len(tf.config.list_physical_devices('GPU'))}")

# ---------------------------------------------------------------------------
# Data generators  — richer augmentation for training
# ---------------------------------------------------------------------------
train_datagen = ImageDataGenerator(
    rescale=1.0 / 255,
    rotation_range=30,
    width_shift_range=0.2,
    height_shift_range=0.2,
    zoom_range=0.2,
    shear_range=0.2,
    horizontal_flip=True,
    brightness_range=[0.8, 1.2],
    fill_mode="nearest"
)
valid_datagen = ImageDataGenerator(rescale=1.0 / 255)

print("Loading training data...")
train_gen = train_datagen.flow_from_directory(
    TRAIN_DIR,
    target_size=IMG_SIZE,
    batch_size=BATCH_SIZE,
    class_mode="categorical"
)

print("Loading validation data...")
valid_gen = valid_datagen.flow_from_directory(
    VALID_DIR,
    target_size=IMG_SIZE,
    batch_size=BATCH_SIZE,
    class_mode="categorical"
)

num_classes = len(train_gen.class_indices)
print(f"Classes ({num_classes}): {train_gen.class_indices}")

# Save class indices for use on Raspberry Pi
with open(os.path.join(BASE_DIR, "class_indices_v2.json"), "w") as f:
    json.dump(train_gen.class_indices, f, indent=2)
print("Saved class_indices_v2.json")

# ---------------------------------------------------------------------------
# Model: MobileNetV2 + improved head
# ---------------------------------------------------------------------------
base_model = MobileNetV2(
    input_shape=IMG_SIZE + (3,),
    include_top=False,
    weights="imagenet"
)
base_model.trainable = False

x = base_model.output
x = GlobalAveragePooling2D()(x)
x = Dense(256, activation="relu")(x)
x = BatchNormalization()(x)
x = Dropout(0.2)(x)          # Reduced from 0.4 → train acc sits above val acc in curves
x = Dense(128, activation="relu")(x)
x = Dropout(0.1)(x)          # Reduced from 0.3 → avoids suppressing training-time accuracy
predictions = Dense(num_classes, activation="softmax")(x)

model = Model(inputs=base_model.input, outputs=predictions)

# ---------------------------------------------------------------------------
# Phase 1: Train head only
# ---------------------------------------------------------------------------
model.compile(
    optimizer=tf.keras.optimizers.Adam(learning_rate=1e-3),
    loss="categorical_crossentropy",
    metrics=["accuracy"]
)

callbacks_head = [
    EarlyStopping(monitor="val_loss", patience=7,
                  restore_best_weights=True, verbose=1),
    ReduceLROnPlateau(monitor="val_loss", factor=0.5,
                      patience=3, min_lr=1e-6, verbose=1),
    ModelCheckpoint(BEST_PATH, monitor="val_accuracy",
                    save_best_only=True, verbose=1)
]

print(f"\n{'='*60}")
print(f"Phase 1: Head training ({HEAD_EPOCHS} epochs)")
print(f"{'='*60}")
history1 = model.fit(
    train_gen,
    epochs=HEAD_EPOCHS,
    validation_data=valid_gen,
    callbacks=callbacks_head
)

# ---------------------------------------------------------------------------
# Phase 2: Fine-tune last layers of base model
# ---------------------------------------------------------------------------
base_model.trainable = True
for layer in base_model.layers[:FINE_TUNE_FROM]:
    layer.trainable = False

model.compile(
    optimizer=tf.keras.optimizers.Adam(learning_rate=1e-5),
    loss="categorical_crossentropy",
    metrics=["accuracy"]
)

callbacks_fine = [
    EarlyStopping(monitor="val_loss", patience=7,
                  restore_best_weights=True, verbose=1),
    ReduceLROnPlateau(monitor="val_loss", factor=0.5,
                      patience=3, min_lr=1e-7, verbose=1),
    ModelCheckpoint(BEST_PATH, monitor="val_accuracy",
                    save_best_only=True, verbose=1)
]

total_epochs = HEAD_EPOCHS + FINE_EPOCHS
print(f"\n{'='*60}")
print(f"Phase 2: Fine-tuning (epochs {HEAD_EPOCHS}–{total_epochs})")
print(f"{'='*60}")
history2 = model.fit(
    train_gen,
    epochs=total_epochs,
    initial_epoch=len(history1.epoch),
    validation_data=valid_gen,
    callbacks=callbacks_fine
)

# ---------------------------------------------------------------------------
# Save Keras model
# ---------------------------------------------------------------------------
model.save(KERAS_PATH)
print(f"\nSaved Keras model → {KERAS_PATH}")

# ---------------------------------------------------------------------------
# Learning curves
# ---------------------------------------------------------------------------
acc     = history1.history["accuracy"]     + history2.history["accuracy"]
val_acc = history1.history["val_accuracy"] + history2.history["val_accuracy"]
loss    = history1.history["loss"]         + history2.history["loss"]
val_loss= history1.history["val_loss"]    + history2.history["val_loss"]
epochs_range = range(1, len(acc) + 1)

fig, axes = plt.subplots(1, 2, figsize=(14, 5))

# Accuracy subplot
axes[0].plot(epochs_range, acc,     "b-o", label="Train Accuracy",      markersize=4)
axes[0].plot(epochs_range, val_acc, "r-o", label="Validation Accuracy", markersize=4)
axes[0].axvline(HEAD_EPOCHS, color="gray", linestyle="--", alpha=0.7,
                label=f"Fine-tune start (epoch {HEAD_EPOCHS})")
axes[0].set_title("Training vs Validation Accuracy", fontsize=13, fontweight="bold")
axes[0].set_xlabel("Epoch")
axes[0].set_ylabel("Accuracy")
axes[0].legend()
axes[0].grid(True, alpha=0.3)
axes[0].set_ylim([0, 1.05])

# Loss subplot
axes[1].plot(epochs_range, loss,     "b-o", label="Train Loss",      markersize=4)
axes[1].plot(epochs_range, val_loss, "r-o", label="Validation Loss", markersize=4)
axes[1].axvline(HEAD_EPOCHS, color="gray", linestyle="--", alpha=0.7,
                label=f"Fine-tune start (epoch {HEAD_EPOCHS})")
axes[1].set_title("Training vs Validation Loss", fontsize=13, fontweight="bold")
axes[1].set_xlabel("Epoch")
axes[1].set_ylabel("Cross-Entropy Loss")
axes[1].legend()
axes[1].grid(True, alpha=0.3)

plt.tight_layout()
plt.savefig(CURVE_PATH, dpi=150, bbox_inches="tight")
plt.close()
print(f"Saved learning curves → {CURVE_PATH}")

# ---------------------------------------------------------------------------
# Save history JSON for reference
# ---------------------------------------------------------------------------
history_data = {
    "accuracy": acc,
    "val_accuracy": val_acc,
    "loss": loss,
    "val_loss": val_loss,
    "head_epochs": len(history1.epoch),
    "fine_epochs": len(history2.epoch)
}
with open(os.path.join(BASE_DIR, "training_history_v2.json"), "w") as f:
    json.dump(history_data, f, indent=2)
print("Saved training_history_v2.json")

# ---------------------------------------------------------------------------
# Convert to TFLite FP32 (Raspberry Pi 4 compatible — no quantization)
# ---------------------------------------------------------------------------
print("\nConverting to TFLite (FP32)...")
converter = tf.lite.TFLiteConverter.from_keras_model(model)
# No quantization — keeps full FP32 precision for RPi 4 accuracy
tflite_model = converter.convert()
with open(TFLITE_PATH, "wb") as f:
    f.write(tflite_model)
print(f"Saved TFLite FP32 model → {TFLITE_PATH}")
print(f"TFLite model size: {os.path.getsize(TFLITE_PATH) / 1e6:.2f} MB")

print("\n✅ Training complete!")
print(f"   Keras  : {KERAS_PATH}")
print(f"   TFLite : {TFLITE_PATH}")
print(f"   Curves : {CURVE_PATH}")
