"""Train an ImageNet MobileNetV2 head, fine-tune its upper layers, then export the best checkpoint."""

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import tensorflow as tf
from tensorflow import keras
from tensorflow.keras.preprocessing.image import ImageDataGenerator

ROOT = Path(__file__).resolve().parent
CLASSES = ["Metal", "Paper", "Plastic"]


def image_batches(directory, batch_size, training=False):
    folders = {p.name for p in directory.iterdir() if p.is_dir()}
    if folders - set(CLASSES) or (training and folders != set(CLASSES)):
        raise ValueError(f"Unexpected class folders in {directory}: {folders}")
    aug = (
        dict(
            rotation_range=30,
            width_shift_range=0.2,
            height_shift_range=0.2,
            zoom_range=0.2,
            shear_range=0.2,
            horizontal_flip=True,
            brightness_range=(0.8, 1.2),
        )
        if training
        else {}
    )
    batches = ImageDataGenerator(rescale=1 / 255, **aug).flow_from_directory(
        str(directory),
        classes=CLASSES,
        target_size=(224, 224),
        interpolation="bilinear",
        class_mode="categorical",
        batch_size=batch_size,
        shuffle=training,
        seed=42,
    )
    if not batches.samples or (training and len(set(batches.classes)) != len(CLASSES)):
        raise ValueError(f"Missing labeled images in {directory}")
    return batches


def train(args):
    keras.utils.set_random_seed(42)
    train_set = image_batches(args.data / "train", args.batch, training=True)
    valid_set = image_batches(args.data / "valid", args.batch)
    args.output.mkdir(parents=True, exist_ok=False)
    best = args.output / "waste_classifier_v2_best.keras"
    inputs = keras.Input((224, 224, 3))
    # Keep the deployed external RGB [0,1] contract, and give ImageNet its [-1,1] input.
    x = keras.layers.Rescaling(2.0, offset=-1.0)(inputs)
    backbone = keras.applications.MobileNetV2(
        input_shape=(224, 224, 3), include_top=False, weights="imagenet"
    )
    backbone.trainable = False
    x = backbone(x, training=False)
    x = keras.layers.GlobalAveragePooling2D()(x)
    x = keras.layers.Dense(256, activation="relu")(x)
    x = keras.layers.BatchNormalization()(x)
    x = keras.layers.Dropout(0.2)(x)
    x = keras.layers.Dense(128, activation="relu")(x)
    x = keras.layers.Dropout(0.1)(x)
    model = keras.Model(inputs, keras.layers.Dense(len(CLASSES), activation="softmax")(x))
    checkpoint = keras.callbacks.ModelCheckpoint(str(best), monitor="val_loss", save_best_only=True)

    def fit(start, count, learning_rate):
        model.compile(
            optimizer=keras.optimizers.Adam(learning_rate),
            loss="categorical_crossentropy",
            metrics=["accuracy"],
        )
        return model.fit(
            train_set,
            validation_data=valid_set,
            initial_epoch=start,
            epochs=start + count,
            callbacks=[
                checkpoint,
                keras.callbacks.EarlyStopping(monitor="val_loss", patience=7),
                keras.callbacks.ReduceLROnPlateau(monitor="val_loss", patience=3, factor=0.5),
            ],
        )

    head = fit(0, args.head_epochs, 0.001)
    model.load_weights(best)
    backbone.trainable = True
    for index, layer in enumerate(backbone.layers):
        layer.trainable = index >= 100 and not isinstance(layer, keras.layers.BatchNormalization)
    fine = fit(len(head.epoch), args.fine_epochs, 0.00001)
    # Keep the global best even when every fine-tuning epoch is worse than the head phase.
    winner = keras.models.load_model(best, compile=False)
    winner.save(args.output / "waste_classifier_v2.keras")
    tflite = tf.lite.TFLiteConverter.from_keras_model(winner).convert()
    (args.output / "waste_classifier_v2_fp32.tflite").write_bytes(tflite)
    (args.output / "class_indices_v2.json").write_text(
        json.dumps(train_set.class_indices, indent=2)
    )
    history = {
        k: head.history[k] + fine.history[k]
        for k in ("accuracy", "val_accuracy", "loss", "val_loss")
    }
    history.update(head_epochs=len(head.epoch), fine_epochs=len(fine.epoch))
    (args.output / "training_history_v2.json").write_text(json.dumps(history, indent=2))
    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    for ax, metric in zip(axes, ("accuracy", "loss")):
        for key in (metric, "val_" + metric):
            ax.plot(range(1, len(history[key]) + 1), history[key], label=key)
        ax.axvline(len(head.epoch) + 0.5, color="gray", linestyle="--")
        ax.set_xlabel("Epoch")
        ax.legend()
    fig.tight_layout()
    fig.savefig(args.output / "learning_curves_v2.png")
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=ROOT / "Dataset")
    parser.add_argument("--output", type=Path, default=ROOT / "runs" / "v2")
    parser.add_argument("--head-epochs", type=int, default=15)
    parser.add_argument("--fine-epochs", type=int, default=15)
    parser.add_argument("--batch", type=int, default=32)
    args = parser.parse_args()
    if min(args.head_epochs, args.fine_epochs, args.batch) < 1:
        parser.error("Epochs and batch size must be positive")
    train(args)
