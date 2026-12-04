"""
diag_camera.py - Standalone Camera + MobileNet Diagnostic
==========================================================
Runs camera and MobileNet independently to determine:
  1. Is the camera delivering DIFFERENT frames each call (not frozen)?
  2. Is the frame in the correct color format (BGR, not XBGR)?
  3. Is MobileNet getting different scores for different inputs?

Usage:  python3 diag_camera.py
"""

import numpy as np
import cv2
import time
import sys
import hashlib

# ---------------------------------------------------------------
# Step 1: Test picamera2 directly and verify frame diversity
# ---------------------------------------------------------------
def test_camera():
    print("\n=== [1/3] Camera Frame Diversity Test ===")
    print("Opening picamera2 with RGB888 format...")

    try:
        from picamera2 import Picamera2
        picam2 = Picamera2()

        # Use the same BGR byte layout as the Pi runtime
        try:
            cfg = picam2.create_video_configuration(
                main={"size": (640, 480), "format": "RGB888"}
            )
            picam2.configure(cfg)
            print("  Format requested: RGB888")
        except Exception as e:
            print(f"  RGB888 failed ({e}), falling back to default...")
            cfg = picam2.create_video_configuration(main={"size": (640, 480)})
            picam2.configure(cfg)

        picam2.start()
        time.sleep(1.0)  # Let camera stabilize

        print("  Capturing 10 frames with 100ms gap, comparing hashes...")
        hashes = []
        shapes = []
        for i in range(10):
            frame = picam2.capture_array()
            h = hashlib.md5(frame.tobytes()).hexdigest()[:8]
            hashes.append(h)
            shapes.append(frame.shape)
            print(f"    Frame {i+1}: shape={frame.shape}, dtype={frame.dtype}, hash={h}")
            time.sleep(0.1)

        picam2.stop()

        unique_hashes = len(set(hashes))
        if unique_hashes == 1:
            print(f"\n  [FAIL] All 10 frames are IDENTICAL (hash: {hashes[0]})")
            print("  The camera is FROZEN - picam2.capture_array() returns same buffer!")
            return None, shapes[0]
        elif unique_hashes < 5:
            print(f"\n  [WARN] Only {unique_hashes}/10 unique frames - camera may be slow")
        else:
            print(f"\n  [PASS] {unique_hashes}/10 unique frames - camera is live!")

        # Return last frame for color test
        return frame, frame.shape

    except ImportError:
        print("  [ERROR] picamera2 not installed")
        return None, None
    except Exception as e:
        print(f"  [ERROR] Camera test failed: {e}")
        return None, None


# ---------------------------------------------------------------
# Step 2: Verify color channel order
# ---------------------------------------------------------------
def test_color_channels(frame):
    print("\n=== [2/3] Color Channel Verification ===")
    if frame is None:
        print("  Skipped (no frame available)")
        return None

    shape = frame.shape
    print(f"  Frame shape: {shape}")

    if len(shape) != 3:
        print(f"  [FAIL] Unexpected frame dimensions: {shape}")
        return None

    channels = shape[2]
    print(f"  Channels: {channels}")

    if channels == 4:
        print("  [WARN] 4-channel frame detected (likely XBGR8888 - our fix handles this)")
        print("  Applying XBGR->BGR conversion: frame[:, :, :3]")
        frame = frame[:, :, :3]
        print(f"  After conversion: shape={frame.shape}")
    elif channels == 3:
        print("  [OK] 3-channel frame (BGR888 or RGB888)")
        # Check if it looks like valid BGR by inspecting a center crop
        h, w = frame.shape[:2]
        center = frame[h//2-20:h//2+20, w//2-20:w//2+20]
        mean_b, mean_g, mean_r = center[:,:,0].mean(), center[:,:,1].mean(), center[:,:,2].mean()
        print(f"  Center crop mean values: B={mean_b:.1f}, G={mean_g:.1f}, R={mean_r:.1f}")
        if mean_b == 0 and mean_g == 0 and mean_r == 0:
            print("  [WARN] All channels are zero! Could be mock/black frame")

    return frame


# ---------------------------------------------------------------
# Step 3: Test MobileNet with static vs live frames
# ---------------------------------------------------------------
def test_mobilenet(live_frame):
    print("\n=== [3/3] MobileNet Inference Test ===")

    try:
        from ai.mobilenet_classifier import WasteClassifier
        classifier = WasteClassifier()

        def infer(frame, label):
            result = classifier.predict(frame)
            print(f"  [{label}] {result}")
            return result

        # Test 1: Black frame (all zeros)
        black = np.zeros((480, 640, 3), dtype=np.uint8)
        s1 = infer(black, "BLACK FRAME")

        # Test 2: White frame
        white = np.full((480, 640, 3), 200, dtype=np.uint8)
        s2 = infer(white, "WHITE FRAME")

        # Test 3: Red frame
        red = np.zeros((480, 640, 3), dtype=np.uint8)
        red[:, :, 2] = 200
        s3 = infer(red, "RED FRAME")

        # Test 4: Live camera frame (if available)
        if live_frame is not None:
            s4 = infer(live_frame, "LIVE CAMERA FRAME")

        # Check if scores are identical across all tests
        if s1 == s2 == s3:
            print("\n  [CRITICAL] Model returns IDENTICAL scores for completely different inputs!")
            print("  The model is broken/severely biased - all inputs map to same output.")
            print("  Check the configured classifier and its input scaling.")
        else:
            print("\n  [OK] Model produces different outputs for different inputs.")
            print("  If MobileNet still gives same score in production, the CAMERA is the issue.")

    except FileNotFoundError:
        print(f"  [ERROR] Model file not found: {model_path}")
        print("  Run this script from the wastebot_pi directory.")
    except Exception as e:
        print(f"  [ERROR] MobileNet test failed: {e}")
        import traceback; traceback.print_exc()


# ---------------------------------------------------------------
# Main
# ---------------------------------------------------------------
if __name__ == "__main__":
    print("=" * 55)
    print("  WasteBot Camera + MobileNet Diagnostic")
    print("  Run from: ~/wastebot_pi/")
    print("=" * 55)

    live_frame, shape = test_camera()
    processed_frame = test_color_channels(live_frame)
    test_mobilenet(processed_frame)

    print("\n=== SUMMARY ===")
    print("Check the output above and share results.")
    print("Camera issue  -> frames are identical hashes")
    print("Color issue   -> frame has 4 channels or wrong values")
    print("Model issue   -> black/white/red frames give same scores")
