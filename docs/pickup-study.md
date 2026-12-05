# Manual and automatic pickup on WasteBot

The team observed unreliable automatic pickup on the original rover. The revised software gives the operator direct control of the gripper through live video. Once the operator has positioned and closed the jaws, the fixed basket allows a repeatable drop sequence. Both ESP32 sketches compile. Grasp success, basket clearance and correct-bin delivery still need measurements on the physical rover. [Operation and wiring](../README.md)

## What the second ESP32 addresses

The original controller drove two wheel PWM outputs and seven servo signals. Its servo code stepped through joint angles with a delay between steps. A 150° move at 15 ms per step occupied the command loop for about 2.25 seconds, during which a wheel command could wait unread. The Pi originally advanced after 0.6 seconds without checking that the arm had finished.

The drive ESP32 now serves the wheels independently. The Pi verifies each board's role over its own USB link, waits for a confirmed wheel stop before entering Arm mode, and waits for completion of each arm action. The arm ESP32 owns the base, shoulder, elbow, wrist, gripper tilt, gripper and sorting lid. It can complete an accepted drop if the phone disconnects.

The available evidence identifies blocking in the original code. It does not establish that the ESP32 exhausted its compute capacity. The classic ESP32 has 16 LEDC channels. Servo supply sag, mechanical load, joint limits and camera alignment can each cause missed pickups. During bench tests, record command timing, supply voltage at the servo connector during a lift, and any board reset reason. [Espressif LEDC documentation](https://docs.espressif.com/projects/arduino-esp32/en/latest/libraries/ledc.html) · [Espressif brownout diagnostics](https://docs.espressif.com/projects/esp-faq/en/latest/development-environment/debugging.html)

## What can be automated now?

The basket stays in a fixed position relative to the arm. An operator who sees a successful grasp can tap **Drop in basket**. The arm first lifts, selects the paper or plastic lid position from the material recorded at Grab, rotates to the basket, opens the jaws, returns home and closes the lid. Servo completion confirms that the sequence ran. Visual observation is still needed to confirm where the item landed. [Drop sequence](../wastebot_arm_esp32/wastebot_arm_esp32.ino)

**Automatic pickup is feasible in a constrained workspace.** YOLO supplies a 2D box and MobileNet supplies a material label. Neither measures the position of the jaws relative to the object. A second controller can execute a movement reliably while the gripper still misses its target.

For a first autonomous trial, fix the camera and stop the rover on a flat surface. Correct lens distortion, then measure at least four non-collinear image-to-floor correspondences in the arm's frame. Test the resulting planar transform on additional points throughout the reachable area. Measure the jaw position, servo offsets and link lengths, and check the error at the jaws against the clearance each grasp allows. A floor-plane transform loses accuracy for grasp points above that plane. Bottles of different heights may need a depth measurement or visual feedback from the gripper. [OpenCV planar homography tutorial](https://docs.opencv.org/4.x/d9/dab/tutorial_homography.html)

Reacquire the object after stopping. An automated controller would need to reject ambiguous or unreachable targets, choose a grasp point, and verify the result. A gripper contact sensor or camera observation of the jaws and basket could supply that evidence. Floor appearance alone can change when an item is pushed aside. These are options for a future experiment.

## Bench trials

| Trial | Evidence to record |
| --- | --- |
| Direction and travel | From the home pose, jog each direction unloaded. Check mechanical limits, jaw clearance and the actual basket angle. Verify both lid positions. |
| Drive and arm separation | Confirm the drive is stopped before the first jog. Try drive controls with a closed gripper and check behavior when either board or the phone disconnects. |
| Manual pickup and fixed drop | Try the same light paper and plastic items several times. Record attempts, successful lifts, correct-bin deposits, jams and cycle times separately. |
| Future automatic pickup | Repeat at the center and edges of the calibrated area with different heights, orientations and lighting. Include metal, empty frames and out-of-reach objects. Compare correct-bin deposits per attempt with the manual results. |
