#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
# Keep Picamera2 and libcamera matched to Raspberry Pi OS Bookworm.
sudo apt-get update
sudo apt-get install -y python3-venv python3-picamera2 libgl1 libglib2.0-0
/usr/bin/python3 -m venv --system-site-packages venv
venv/bin/python -m pip install -r requirements.txt
venv/bin/python -c "import flask, serial, picamera2; from ai.ai_manager import AIManager; AIManager()"
echo "Start the controller with bash run_wastebot.sh"
