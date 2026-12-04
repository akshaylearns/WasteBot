For our final-year Computer Science and Engineering project at St. Thomas College of Engineering & Technology, we built WasteBot, a four-wheel robot designed to collect and sort paper and plastic.

We split the work across a phone, a Raspberry Pi 4 and an ESP32. Our Flutter app connected to the Pi so an operator could steer the robot and see the camera feed. On the Pi, YOLO located potential waste and MobileNetV2 classified the material. The ESP32 controlled the wheels, arm and bin lid.

Our recorded MobileNetV2 evaluation reached 96.78% accuracy across 1,056 test images of metal, paper and plastic. The physical prototype taught us something the image test couldn’t tell us. Recognizing a bottle and getting it into the correct bin are two very different milestones. Automatic pickup proved unreliable on our single-controller setup.

The next design we’re exploring gives the arm its own ESP32 and lets the operator trigger a pickup from the phone. That would let us measure missed grasps, dropped items and correct-bin deposits one attempt at a time.

WasteBot was a team project by Akshay Deepak Sudarshana, Athul Sathyan, Bhagya Lekshmi S and Christy Shiju George, guided by Dr. Ram Mohan N R.

#EmbeddedSystems #Robotics #ComputerVision #FinalYearProject
