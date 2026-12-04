
import cv2
import logging
import threading
import time
import config

class Camera:
    def __init__(self, source=0, width=config.CAMERA_WIDTH, height=config.CAMERA_HEIGHT):
        self.logger = logging.getLogger("Camera")
        self.source = source
        self.width = width
        self.height = height
        self.cap = None
        self.frame = None
        self.lock = threading.Lock()
        self.running = False

    def start(self):
        """Starts the camera capture thread."""
        try:
            self.logger.info(f"Attempting to open camera index {self.source}...")

            backends = [
                (self.source, cv2.CAP_ANY),
                (self.source, cv2.CAP_V4L2)
            ]

            for src, backend in backends:
                self.logger.info(f"Trying OpenCV backend {backend} for camera index {src}...")

                self.cap = cv2.VideoCapture(src, backend)

                if self.cap.isOpened():
                    # Warm-up delay: Critical for some USB cameras on Pi before reading
                    time.sleep(1.0)

                    # Retry loop: webcams often drop the first few frames while initializing
                    for attempt in range(5):
                        ret, test_frame = self.cap.read()
                        if ret:
                            break
                        self.logger.debug(f"Frame read failure on attempt {attempt+1}, retrying...")
                        time.sleep(0.5)

                    if ret:
                        self.logger.info(f"Camera opened successfully on backend {backend}")

                        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
                        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)

                        self.running = True
                        self.thread = threading.Thread(target=self._capture_loop, daemon=True)
                        self.thread.start()
                        return
                    else:
                        self.logger.warning(f"Backend {backend} connected, but failed to read frame.")
                        self.cap.release()
                else:
                    self.logger.warning(f"Backend {backend} failed to open camera index {src}.")

            # Native Raspberry Pi Camera Module fallback (picamera2)
            self.logger.warning("OpenCV failed. Trying native Pi Camera (picamera2) fallback...")
            try:
                # Local import to prevent crashing if not installed
                from picamera2 import Picamera2

                self.picam2 = Picamera2()
                # Picamera2 RGB888 supplies B,G,R bytes in NumPy memory.
                video_config = self.picam2.create_video_configuration(
                    main={"size": (self.width, self.height), "format": "RGB888"}
                )
                self.picam2.configure(video_config)
                self.picam2.start()

                # Check if we can grab an array
                test_frame = self.picam2.capture_array()
                if test_frame is not None:
                    self.logger.info("picamera2 initialized successfully.")
                    self.running = True
                    self.thread = threading.Thread(target=self._picam2_capture_loop, daemon=True)
                    self.thread.start()
                    return
                else:
                    self.logger.error("picamera2 started, but returned empty array.")
                    self.picam2.stop()

            except ImportError:
                self.logger.error("picamera2 library not found. Install python3-picamera2 using apt and enable system site packages")
            except Exception as e:
                self.logger.error(f"picamera2 fallback failed: {e}")
                if hasattr(self, 'picam2'):
                    self.picam2.stop()

            self.logger.error(f"All backends failed to initialize camera on index {self.source}.")

            # FALLBACK MOCK MODE (Prevents Segmentation Fault when unplugged)
            self.logger.warning("Starting MOCK CAMERA MODE to prevent system crash.")
            self.running = True
            self.thread = threading.Thread(target=self._mock_capture_loop, daemon=True)
            self.thread.start()

        except Exception as e:
            self.logger.error(f"Critical error starting camera: {e}")
            self.logger.warning("Falling back to MOCK CAMERA MODE.")
            self.running = True
            self.thread = threading.Thread(target=self._mock_capture_loop, daemon=True)
            self.thread.start()

    def _mock_capture_loop(self):
        """Generates a dummy frame when the real camera fails, preventing app crashes."""
        import numpy as np
        while self.running:
            # Create a black image
            mock_frame = np.zeros((self.height, self.width, 3), dtype=np.uint8)
            # Add text
            cv2.putText(mock_frame, "MOCK CAMERA (Check Pi Camera Hardware)", (50, self.height // 2),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)

            with self.lock:
                self.frame = mock_frame

            time.sleep(1 / config.CAMERA_FPS)

    def _picam2_capture_loop(self):
        """Reads frames directly from the native picamera2 object."""
        while self.running and hasattr(self, 'picam2'):
            try:
                # Capture a raw array efficiently
                frame = self.picam2.capture_array()
                if frame is not None:
                    with self.lock:
                        self.frame = frame
                time.sleep(1 / config.CAMERA_FPS)
            except Exception as e:
                with self.lock:
                    self.frame = None
                self.logger.error(f"picamera2 capture error: {e}")
                time.sleep(1)

    def stop(self):
        self.running = False

        # Note: We deliberately DO NOT call self.picam2.stop() or self.thread.join() here.
        # picamera2.capture_array() is a blocking call. If the background thread is blocked
        # waiting for a frame, calling .stop() or .join() from the main thread will cause
        # a permanent deadlock.
        # Because the thread was started with daemon=True, Python will automatically and
        # safely kill it the moment the main program exits. The OS will automatically
        # release the camera hardware resources.

        if hasattr(self, 'cap') and self.cap:
            try:
                self.cap.release()
            except: pass

        self.logger.info("Camera stopped")

    def _capture_loop(self):
        fail_count = 0
        while self.running and self.cap.isOpened():
            ret, frame = self.cap.read()
            if ret:
                fail_count = 0
                with self.lock:
                    self.frame = frame
            else:
                with self.lock:
                    self.frame = None
                fail_count += 1
                if fail_count % 10 == 0:
                     self.logger.warning(f"Failed to read frame {fail_count} times consecutively")

                if fail_count > 50:
                    self.logger.error("Too many read failures. Restarting capture...")
                    self.cap.release()
                    time.sleep(1)
                    self.cap.open(self.source) # Try to reopen
                    fail_count = 0

                time.sleep(0.1)

            time.sleep(1 / config.CAMERA_FPS)

    def get_frame(self):
        """Returns the latest frame (copy)."""
        with self.lock:
            if self.frame is not None:
                return self.frame.copy()
            return None
