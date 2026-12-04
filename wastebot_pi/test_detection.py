import logging
import time
import cv2
import sys
import os

# Ensure project root is in path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

import config
from ai.ai_manager import AIManager

# Configure Logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger("TestDetection")

def main():
    logger.info("Initializing AI Manager...")
    ai = AIManager()

    try:
        # 1. Test Camera
        logger.info("--- Testing Camera ---")
        ai.camera.start()
        time.sleep(2) # Warmup

        frame = ai.camera.get_frame()
        if frame is None:
            logger.error("FAIL: Camera did not return a valid frame.")
        else:
            logger.info(f"SUCCESS: Camera returned frame of shape {frame.shape}")
            cv2.imwrite("test_capture.jpg", frame)
            logger.info("Saved test_capture.jpg")

        # 2. Test MobileNet (with Camera Frame)
        logger.info("\n--- Testing MobileNet on Camera Frame ---")
        if frame is not None:
            detection = ai.run_mobilenet_roi()
            if detection:
                logger.info(f"Prediction: {detection}")
            else:
                logger.info("No object detected (or low confidence).")
        else:
            logger.warning("Skipping Camera MobileNet test due to no frame.")

        # 3. Test MobileNet (with Dummy Image) - To verify model loads on Pi
        logger.info("\n--- Testing MobileNet with Dummy Image (Black) ---")
        dummy_frame = cv2.imread("test_capture.jpg") if frame is not None else None

        if dummy_frame is None:
             import numpy as np
             dummy_frame = np.zeros((480, 640, 3), dtype=np.uint8)
             logger.info("Created black dummy image.")

        # Manually invoke classifier
        # Create a center crop to mimic run_mobilenet_roi
        h, w, _ = dummy_frame.shape
        cw, ch = 300, 300
        x1 = max(0, (w - cw) // 2)
        y1 = max(0, (h - ch) // 2)
        crop = dummy_frame[y1:y1+ch, x1:x1+cw]

        result = ai.classifier.predict(crop)
        logger.info(f"Dummy Image Prediction: {result}")

    except Exception as e:
        logger.exception(f"Test Failed: {e}")
    finally:
        ai.stop()

if __name__ == "__main__":
    main()
