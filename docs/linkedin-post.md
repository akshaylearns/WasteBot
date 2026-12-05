Our final-year robot could recognize a plastic bottle in a camera frame. Getting the gripper around that bottle turned out to be the harder part.

At St. Thomas College of Engineering & Technology, our team built WasteBot, a four-wheel rover designed to collect paper and plastic. We used Flutter for driving and live video, a Raspberry Pi 4 for vision, and an ESP32 for the wheels, arm and sorting lid. YOLO located waste in the frame and MobileNetV2 classified the material.

Automatic pickup was unreliable on our prototype. The camera and arm disagreed about where the jaws should go, and long servo movements occupied the shared controller. In the revised software, the arm has a dedicated ESP32. The operator can watch the feed, move left, right, up or down, then grab or release. Once the operator has a grip on paper or plastic, one tap runs the drop sequence for the basket mounted on the rover.

Revisiting the training data taught us something too. Some of the same images appeared in both training and test folders. After excluding exact duplicates, the deployed classifier correctly identified 1,265 of 1,296 archive images. The next hardware trial will measure how often the robot lifts an item and delivers it to the right bin.

WasteBot was a team project by Akshay Deepak Sudarshana, Athul Sathyan, Bhagya Lekshmi S and Christy Shiju George, guided by Dr. Ram Mohan N R.

#EmbeddedSystems #Robotics #ComputerVision #FinalYearProject
