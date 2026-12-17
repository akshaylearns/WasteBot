Our final-year robot could recognize a plastic bottle in a camera frame. Getting the gripper around that bottle turned out to be the harder part.

At St. Thomas College of Engineering & Technology, our team built WasteBot, a four-wheel rover designed to collect paper and plastic. We used Flutter for driving and live video, a Raspberry Pi 4 for vision, and an ESP32 for the wheels, arm and sorting lid. YOLO located waste in the frame and MobileNetV2 classified the material.

Automatic pickup was unreliable on our prototype. The camera and arm disagreed about where the jaws should go, and long servo movements occupied the shared controller. In the revised software, the arm has a dedicated ESP32. The operator can watch the feed, move left, right, up or down, then grab or release. Once the operator has a grip on paper or plastic, one tap runs the drop sequence for the basket mounted on the rover.

Our evaluation focused on paper and plastic because we had too few suitable metal images. While reviewing the data, we found that different exports of the same photos appeared across the training and test folders. After grouping those variants, the deployed classifier correctly identified 38 of 41 paper images and 49 of 53 plastic images. The next hardware trial will measure how often the robot lifts an item and delivers it to the right bin.

WasteBot was a team project by Akshay Deepak Sudarshana, Athul Sathyan, Bhagya Lekshmi S and Christy Shiju George, guided by Dr. Ram Mohan N R.

Project code and MobileNet dataset: https://github.com/akshaylearns/WasteBot

#EmbeddedSystems #Robotics #ComputerVision #FinalYearProject
