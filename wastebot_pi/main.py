
import logging
import sys
import time
from core.state_machine import StateMachine
from comms.comms_manager import CommsManager
from comms.video_stream import VideoStreamer
from ai.ai_manager import AIManager

# Configure Logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("Main")

# Enable DEBUG-level for WasteClassifier only, to see raw model output scores
logging.getLogger("WasteClassifier").setLevel(logging.DEBUG)

def main():
    logger.info("WasteBot System Initializing...")

    try:
        # 1. Initialize Communication Manager (UART + Socket)
        comms = CommsManager()
        comms.start()

        # 2. Initialize AI Manager (Models + Camera)
        ai = AIManager()
        ai.start()

        # 3. Initialize Video Streamer
        video_streamer = VideoStreamer(ai.camera)

        # 4. Initialize State Machine
        sm = StateMachine(comms, ai)

        # Link state machine to video streamer so it can pause during STANDBY
        video_streamer.set_state_machine(sm)
        video_streamer.start()

        # 5. Run System
        logger.info("Initialization Complete. Starting State Machine.")
        sm.run()

    except KeyboardInterrupt:
        logger.info("Shutting down...")
    except Exception as e:
        logger.exception(f"Critical System Failure: {e}")
        raise
    finally:
        # Cleanup
        if 'comms' in locals(): comms.stop()
        if 'video_streamer' in locals(): video_streamer.stop()
        if 'ai' in locals(): ai.stop()

if __name__ == "__main__":
    main()
