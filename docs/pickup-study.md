# Can WasteBot pick waste with a second ESP32?

**Recommendation.** Start with an operator-triggered pickup at a marked spot. The operator drives WasteBot into position using the existing video feed, stops the chassis, selects paper or plastic, and taps **Pick** once. A dedicated arm ESP32 runs one calibrated sequence and reports its progress through the Pi. This gives the team a way to measure grasp reliability before automating the choice of target. The following design is a proposal awaiting approval.

## What the original failure tells us

The team reports that the single-ESP prototype failed to pick waste reliably. The archived firmware shows at least one direct source of interference. Seven servo outputs and two wheel PWM outputs share one controller. The arm advances its joints one degree at a time and calls `delay()` between steps. A 150° move at 15 ms per step occupies the command loop for about 2.25 seconds, before settling or gripping. During that interval, the firmware cannot read a new serial command. The Pi used to advance to its next step after 0.6 seconds regardless of the reply. The corrected code now waits for the board’s matching completion message.

On the classic ESP32, nine PWM outputs fit within the chip’s 16 LEDC channels. The original Arduino 3.x motor code used automatic channel allocation while the servo library assigned channels separately. The repository now explicitly places motors on channels 14 and 15. This addresses a possible resource collision. It does not identify the cause of the prototype failure. The board variant, mechanical load, servo supply voltage during a lift, reset log and joint positions still need to be measured. Brownout can reset an ESP32 even when its firmware fits comfortably in memory. [Espressif LEDC documentation](https://docs.espressif.com/projects/arduino-esp32/en/latest/libraries/ledc.html) · [Espressif brownout diagnostics](https://docs.espressif.com/projects/esp-faq/en/latest/development-environment/debugging.html)

## Proposed division of work

| Component | Responsibility |
| --- | --- |
| Flutter app | Keep video visible while the arm moves. In pickup mode, show the selected bin, Pick, Cancel, and the latest confirmed arm stage. Permit one request at a time. |
| Raspberry Pi | Keep the phone’s single connection. Validate controller roles, stop the drive and wait for its acknowledgement, lock movement, dispatch the arm request, and relay progress. Both manual and later automatic pickup would use this same sequence. |
| Drive ESP32 | Own the TB6612FNG signals and wheels. Continue servicing Stop while the arm is moving. Never drive while a pickup is in progress. |
| Arm ESP32 | Own the six arm/gripper signal pins and the bin lid. Advance through home, approach, close, lift, select lid, release, and return home. Poll for cancellation between small movement steps. |

Use two independent USB serial links to the Pi at the existing 115200 baud. Bind each to a stable Linux device identifier and verify a drive/arm role in its startup response. Where identical adapters lack unique serial numbers, bind by physical USB port and verify the reported role after reboot. Reusing `/dev/ttyUSB0` and `/dev/ttyUSB1` by enumeration order can route commands to the wrong board. pySerial exposes USB serial numbers and physical locations for this check. [pySerial port enumeration](https://pyserial.readthedocs.io/en/latest/tools.html#serial-tools-list-ports)

Retain the arm harness where practical and move its signal leads to the arm board. Confirm the exact board variant, pinout, startup pin constraints, and number of available PWM outputs before assigning pins. Use regulated actuator power sized for the servos under simultaneous load, with a common signal ground. Verify voltage at the servo connector during a lift and at the ESP32 during wheel starts. Splitting the boards can isolate command processing while both still experience the same supply dip.

## One pickup from the phone

1. The operator aligns one item with the marked pickup spot using the video and selects the destination bin. Fixed-point pickup avoids requiring a reliable pixel-to-arm conversion for the first trial.
2. The Pi assigns a request ID, sends Stop to the drive board, and waits for its reply. If either board is unavailable or the arm is busy, the Pi rejects the request and leaves the chassis stationary.
3. The arm accepts that ID once and reports the current stage, followed by completion or fault. Repeated taps, retries, or a phone reconnect query the same request instead of issuing a second grip.
4. Cancellation or a lost connection stops the chassis and prevents the next arm stage. The arm needs a defined hold or retreat for each stage, especially if it is carrying an object. A timeout leaves the job unresolved until the operator inspects the arm. Drive control resumes only after a confirmed safe arm position.

This interprets *mobile controlled* as operator positioning, bin selection, and one-tap pickup. Individual joint sliders would be a separate interface decision. A completed servo sequence tells the phone which commands executed. A person observing the first bench trials must still record whether the object reached the correct bin.

## Can the robot choose and pick a target automatically?

**Yes, within a calibrated workspace.** A fixed camera, a stationary chassis, a flat surface and a restricted range of item heights make a reasonable first experiment. The current ONNX detector supplies a 2D bounding box. The existing firmware maps its center to angles using a 640 × 480 image. Its recheck compares the object’s center between frames. An object can stay perfectly still while the gripper misses by several centimetres.

For the automatic trial, measure the camera intrinsics, correct lens distortion, and record at least four non-collinear correspondences between image points and measured positions on the pickup plane. Verify the fitted transform on additional grid points. Measure servo zero offsets, link lengths, travel limits and reachable positions. Convert a point on that plane to a calibrated joint pose and reject points outside the verified region. Measure targeting error at the jaws relative to the opening available for each object. A single ground-plane transform loses accuracy when the grasp point rises above the plane. [OpenCV’s homography tutorial](https://docs.opencv.org/4.x/d9/dab/tutorial_homography.html)

Detect from a fresh frame after the chassis stops, associate the same item across frames, classify its crop, and skip low-confidence, unreachable, lost or ambiguous targets. Choose a feasible grasp point for irregular paper or bottles rather than assuming every box center can be gripped. Use a visible gripper reference or measured end-effector pose to check alignment. To claim autonomous *collection*, also verify that the object was held and deposited. Options for a later trial include camera reinspection of the pickup area and bin, or a gripper contact sensor. A cleared patch of floor alone can also mean the object was pushed aside.

## Bench sequence and decision criteria

| Trial | What to record | Decision |
| --- | --- | --- |
| Existing electronics | Power rails during lift and wheel start, ESP reset reason, command-to-reply timings, PWM allocation and motion of each joint | Establish whether contention, supply sag or mechanics reproduce the fault. |
| Arm on its own | Empty gripper home/reach poses, then a single light item at a fixed mark. Confirm clearance and both lid directions. | Stop and recalibrate any joint that hits a limit or misses the mark. |
| Two boards with phone | A stop request during arm motion, repeated Pick taps, unplug each link in turn, reconnect and power-cycle. | Require one action per request, an identifiable fault for each unplug, and zero unintended chassis movements. |
| Repeated fixed-point picks | Suggested initial set of 20 attempts per material. Count approaches, successful lifts and correct-bin deposits separately. Record slips, jams and cycle time. | Agree the required success rate before testing. Use observed correct-bin deposits divided by all attempts. |
| Automatic grid | Repeat at the center and edges of reach, with multiple orientations and lighting conditions. Include metal, empty frames and out-of-reach items. | Compare with the fixed-point baseline. Record rejected targets and false pickup attempts separately. |

The hardware team can make the second ESP decision independently of the vision work. A drive controller that still answers Stop during a long arm movement is a measurable improvement even if the first automatic grasp misses.
