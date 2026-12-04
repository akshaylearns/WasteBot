from ultralytics import YOLO
from pathlib import Path

def main():
    print("Starting YOLOv8 training on Waste Dataset...")

    # Initialize the YOLOv8m model as requested.
    model = YOLO("yolov8m.pt")

    # Using 1 epoch and a small image size to quickly gather metrics and export
    dataset_yaml = str(Path(__file__).resolve().parent / "WasteDataset" / "data.yaml")

    results = model.train(
        data=dataset_yaml,
        epochs=1,
        imgsz=160,
        batch=16,
        device=0,
        workers=0,
        name="waste_detection_model_fast",
        exist_ok=True
    )

    print("\n--- Training Completed ---")

    print("Evaluating model...")
    metrics = model.val(split='test')

    print("\n--- Evaluation Metrics on Test Split ---")
    print(f"mAP@50: {metrics.box.map50:.4f}")
    print(f"mAP@50-95: {metrics.box.map:.4f}")

    if len(metrics.box.p) > 0:
        print(f"Precision: {metrics.box.p[0]:.4f}")
        print(f"Recall: {metrics.box.r[0]:.4f}")

    print("\n--- Exporting Model ---")
    path = model.export(format="onnx", imgsz=640, half=False)
    print(f"Exported to ONNX successfully at {path}")

if __name__ == "__main__":
    main()
