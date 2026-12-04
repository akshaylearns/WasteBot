#!/usr/bin/env python3
"""
WasteBot Arm Demo - Standalone Pick & Drop Demonstration
=========================================================
Run this SEPARATELY from main.py when you want to demonstrate
the robotic arm's pick-and-drop capability.

Usage:
    python3 arm_demo.py              # Interactive menu
    python3 arm_demo.py --auto       # Full auto demo (detect -> pick -> drop)
"""

from comms.esp_uart import ESPUART
import time
import sys
import logging
import config

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger("ArmDemo")

# ─── Camera + AI (Lightweight) ───────────────────────────────
class SimpleDetector:
    """Minimal detector for the arm demo - uses the same models as main.py."""
    def __init__(self):
        self.ai = None

    def start(self):
        from ai.ai_manager import AIManager
        self.ai = AIManager()
        self.ai.start()

    def detect_waste(self):
        targets = self.ai.run_yolo()
        if not targets:
            return None
        target = targets[0]
        label = self.ai.classify_crop(target["bbox"], target["frame"])
        if label not in ("PAPER", "PLASTIC"):
            return None
        from core.state_machine import StateMachine
        x, y = StateMachine._arm_coordinates(target)
        return x, y, label

    def stop(self):
        if self.ai is not None:
            self.ai.stop()

# ─── Demo Sequences ──────────────────────────────────────────
def full_pick_drop(esp, cx, cy, waste_type):
    """Execute the complete pick-and-drop sequence."""
    print(f"\n{'='*50}")
    print(f"  PICK & DROP: {waste_type} at ({cx}, {cy})")
    print(f"{'='*50}\n")

    # Step 1: Pre-Pick (hover above target)
    print("[1/5] Pre-Pick: Moving arm above target...")
    if not esp.send_command({"cmd": "PRE_PICK", "x": cx, "y": cy}, wait_for_ack=True):
        print("  ✗ PRE_PICK failed!")
        return False
    print("  ✓ Arm positioned above target")
    time.sleep(0.5)

    # Step 2: Grip (lower and grab)
    print("[2/5] Grip: Lowering and grabbing...")
    if not esp.send_command({"cmd": "GRIP", "x": cx, "y": cy}, wait_for_ack=True):
        print("  ✗ GRIP failed!")
        return False
    print("  Grip routine completed")
    time.sleep(0.5)

    # Step 3: Open bin lid
    print(f"[3/5] Opening {waste_type} bin...")
    if not esp.send_command({"cmd": "BIN", "type": waste_type, "action": "OPEN"}, wait_for_ack=True):
        print("  ✗ BIN OPEN failed!")
        return False
    print(f"  ✓ {waste_type} bin open")
    time.sleep(0.5)

    # Step 4: Drop into bin
    print(f"[4/5] Dropping into {waste_type} bin...")
    if not esp.send_command({"cmd": "DROP", "type": waste_type}, wait_for_ack=True):
        print("  ✗ DROP failed!")
        return False
    print("  Drop routine completed")
    time.sleep(0.5)

    # Step 5: Close bin
    print(f"[5/5] Closing bin...")
    if not esp.send_command({"cmd": "BIN", "type": waste_type, "action": "CLOSE"}, wait_for_ack=True):
        print("  ✗ BIN CLOSE failed!")
        return False
    print("  ✓ Bin closed, arm returned home")

    print(f"\n  ✅ Pick & Drop Complete for {waste_type}!\n")
    return True

def auto_demo(esp, detector):
    """Automatic demo: detect waste with camera, then pick and drop."""
    print("\n" + "="*50)
    print("  AUTOMATIC ARM DEMO")
    print("  Place waste in front of the camera, then press Enter")
    print("="*50)
    input("\nPress Enter when ready...")

    # Scan multiple times for a reliable detection
    print("\nScanning for waste...")
    result = None
    for i in range(10):
        result = detector.detect_waste()
        if result:
            break
        print(f"  Scan {i+1}/10 - nothing found...")
        time.sleep(0.3)

    if not result:
        print("\n  ✗ No waste detected! Try placing the object closer to the camera.")
        return False

    cx, cy, waste_type = result
    return full_pick_drop(esp, cx, cy, waste_type)

def manual_demo(esp):
    """Manual demo: user specifies coordinates and type."""
    print("\n" + "="*50)
    print("  MANUAL ARM DEMO")
    print("="*50)

    try:
        cx = int(input("  Enter X coordinate (0-639, center=320): ") or "320")
        cy = int(input("  Enter Y coordinate (0-479, center=240): ") or "240")
        print("  Waste type:")
        print("    1. PLASTIC")
        print("    2. PAPER")
        choice = input("  Select (1/2): ").strip()
        waste_type = "PAPER" if choice == "2" else "PLASTIC"
        if choice not in ("1", "2", "") or not (0 <= cx < 640 and 0 <= cy < 480):
            raise ValueError
    except ValueError:
        print("Invalid selection or coordinate. No arm command sent.")
        return False

    return full_pick_drop(esp, cx, cy, waste_type)

# ─── Main ────────────────────────────────────────────────────
def main():
    esp = ESPUART()
    esp.start()
    detector = None

    if not esp.ready.is_set():
        esp.stop()
        print("Cannot connect to ESP32. Check USB cable and port.")
        sys.exit(1)

    auto_mode = "--auto" in sys.argv

    try:
        if auto_mode:
            detector = SimpleDetector()
            detector.start()
            auto_demo(esp, detector)
        else:
            while True:
                print("\n╔══════════════════════════════════════╗")
                print("║     WasteBot Arm Demo                ║")
                print("╠══════════════════════════════════════╣")
                print("║  1. Auto Pick & Drop (Camera + AI)   ║")
                print("║  2. Manual Pick & Drop (Enter coords)║")
                print("║  3. Test Bin Servo Only               ║")
                print("║  4. Run Drop and Return Home                 ║")
                print("║  5. Exit                              ║")
                print("╚══════════════════════════════════════╝")

                choice = input("  Select (1-5): ").strip()

                if choice == "1":
                    if detector is None:
                        detector = SimpleDetector()
                        detector.start()
                    auto_demo(esp, detector)
                elif choice == "2":
                    manual_demo(esp)
                elif choice == "3":
                    print("\n  Testing bin servos...")
                    wtype = input("  Type (PLASTIC/PAPER): ").strip().upper() or "PLASTIC"
                    if wtype not in ("PAPER", "PLASTIC") or not esp.send_command({"cmd": "BIN", "type": wtype, "action": "OPEN"}, wait_for_ack=True):
                        print("Bin open failed")
                        continue
                    time.sleep(2)
                    if esp.send_command({"cmd": "BIN", "type": wtype, "action": "CLOSE"}, wait_for_ack=True):
                        print("  Bin test completed")
                elif choice == "4":
                    print("\n  Resetting arm...")
                    if esp.send_command({"cmd": "DROP", "type": "PLASTIC"}, wait_for_ack=True):
                        print("  Drop and return routine completed")
                elif choice == "5":
                    break
                else:
                    print("  Invalid choice.")

    except KeyboardInterrupt:
        print("\nShutting down...")
    finally:
        if detector:
            detector.stop()
        esp.stop()
        print("Disconnected.")

if __name__ == "__main__":
    main()
