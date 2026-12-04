import 'dart:async';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../state/app_state.dart';
import '../widgets/live_camera_feed.dart';
import '../widgets/robot_controller.dart';
import 'standby_screen.dart';

class ActiveModeScreen extends ConsumerStatefulWidget {
  static const routeName = '/active';
  const ActiveModeScreen({super.key});

  @override
  ConsumerState<ActiveModeScreen> createState() => _ActiveModeScreenState();
}

class _ActiveModeScreenState extends ConsumerState<ActiveModeScreen> {
  bool _controlsEnabled = false;
  StreamSubscription? _msgSub;
  bool _popupShowing = false;

  @override
  void initState() {
    super.initState();
    // Send mode change command explicitly on screen open
    WidgetsBinding.instance.addPostFrameCallback((_) {
      final pi = ref.read(piSocketProvider);
      pi.send({"type": "MODE", "value": "ACTIVE"});

      // Listen for detection/classification messages from the Pi
      _msgSub = pi.messageStream.listen((data) {
        if (!mounted) return;
        if (data['type'] == 'STATUS' && data['msg'] != null) {
          final enabled = data['mode'] == 'ACTIVE';
          if (enabled != _controlsEnabled) setState(() => _controlsEnabled = enabled);
          final msg = data['msg'] as String;
          // Check if this is a waste detection message
          if (msg.contains('Detected')) {
            _showDetectionPopup(msg);
          }
        }
      });
    });
  }

  @override
  void dispose() {
    _msgSub?.cancel();
    super.dispose();
  }

  void _showDetectionPopup(String message) {
    if (_popupShowing || !mounted) return;
    _popupShowing = true;

    // Parse waste type from message like "Detected PLASTIC (0.88) [Arm Disabled]"
    String wasteType = 'Waste';
    double? confidence;
    if (message.contains('PLASTIC')) {
      wasteType = 'Plastic';
    } else if (message.contains('PAPER')) {
      wasteType = 'Paper';
    }
    final confMatch = RegExp(r'\((\d+\.\d+)\)').firstMatch(message);
    if (confMatch != null) {
      confidence = double.tryParse(confMatch.group(1)!);
    }

    IconData icon;
    Color iconColor;
    if (wasteType == 'Plastic') {
      icon = Icons.local_drink;
      iconColor = Colors.blue;
    } else if (wasteType == 'Paper') {
      icon = Icons.description;
      iconColor = Colors.orange;
    } else {
      icon = Icons.delete;
      iconColor = Colors.grey;
    }

    showDialog(
      context: context,
      barrierDismissible: true,
      builder: (_) => AlertDialog(
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20)),
        title: Row(
          children: [
            Icon(icon, color: iconColor, size: 28),
            const SizedBox(width: 10),
            const Text('Waste Classified'),
          ],
        ),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 12),
              decoration: BoxDecoration(
                color: iconColor.withValues(alpha: 0.1),
                borderRadius: BorderRadius.circular(12),
              ),
              child: Text(
                wasteType.toUpperCase(),
                style: TextStyle(
                  fontSize: 28,
                  fontWeight: FontWeight.bold,
                  color: iconColor,
                ),
              ),
            ),
            const SizedBox(height: 12),
            if (confidence != null) Text(
              'Confidence: ${(confidence * 100).toStringAsFixed(1)}%',
              style: const TextStyle(fontSize: 16, color: Colors.black54),
            ),
          ],
        ),
        actions: [
          TextButton(
            onPressed: () {
              Navigator.of(context).pop();
            },
            child: const Text('OK'),
          ),
        ],
      ),
    ).then((_) {
      _popupShowing = false;
    });
  }

  @override
  Widget build(BuildContext context) {
    final svc = ref.read(robotServiceProvider);

    return Scaffold(
      appBar: AppBar(
        title: const Text('Active Mode'),
        backgroundColor: Colors.transparent,
        elevation: 0,
        foregroundColor: Colors.black87,
        actions: [
          IconButton(
            icon: const Icon(Icons.stop_circle_outlined, color: Colors.red, size: 32),
            tooltip: 'Stop & Disconnect',
            onPressed: () {
              final pi = ref.read(piSocketProvider);
              pi.send({"type": "CONTROL", "action": "STOP"});
              pi.disconnect();
              Navigator.of(context, rootNavigator: true).pushReplacementNamed('/connect');
            },
          ),
          const SizedBox(width: 8),
        ],
      ),
      body: Container(
        padding: const EdgeInsets.all(12),
        decoration: const BoxDecoration(
          gradient: LinearGradient(
            colors: [Color(0xFFDFF9F6), Color(0xFFE7FCFA)],
            begin: Alignment.topCenter,
            end: Alignment.bottomCenter,
          ),
        ),
        child: Column(
          children: [
            // 🤖 Robot Mode Switch Card
            Container(
              margin: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
              decoration: const BoxDecoration(
                color: Colors.white,
                borderRadius: BorderRadius.all(Radius.circular(16)),
                boxShadow: [
                  BoxShadow(
                    color: Color(0x19000000),
                    blurRadius: 6,
                    offset: Offset(0, 3),
                  ),
                ],
              ),
              child: Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  const Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        'Robot Mode',
                        style: TextStyle(
                          fontSize: 14,
                          color: Colors.grey,
                          fontWeight: FontWeight.w500,
                        ),
                      ),
                      SizedBox(height: 4),
                      Text(
                        'Active',
                        style: TextStyle(
                          fontSize: 20,
                          fontWeight: FontWeight.bold,
                          color: Colors.black87,
                        ),
                      ),
                    ],
                  ),
                  ElevatedButton.icon(
                    onPressed: () {
                      Navigator.pushReplacementNamed(
                          context, StandbyScreen.routeName);
                    },
                    style: ElevatedButton.styleFrom(
                      backgroundColor: const Color(0xFF91D93F),
                      shape: RoundedRectangleBorder(
                        borderRadius: BorderRadius.circular(30),
                      ),
                      padding: const EdgeInsets.symmetric(
                          horizontal: 20, vertical: 10),
                    ),
                    icon: const Icon(Icons.play_arrow, color: Colors.purple),
                    label: const Text(
                      'Standby',
                      style: TextStyle(
                        fontSize: 16,
                        fontWeight: FontWeight.w600,
                        color: Colors.purple,
                      ),
                    ),
                  ),
                ],
              ),
            ),

            const SizedBox(height: 10),

            // 🖥️ Camera feed
            Expanded(
              flex: 3,
              child: LiveCameraFeed(key: ValueKey(ref.watch(piSocketProvider).connectedIp ?? 'active_cam')),
            ),

            const SizedBox(height: 10),

            // 🎮 Robot Controller (no speed slider, no simulate button)
            Card(
              shape: RoundedRectangleBorder(
                borderRadius: BorderRadius.circular(12),
              ),
              elevation: 4,
              margin: const EdgeInsets.symmetric(vertical: 8),
              child: Padding(
                padding:
                    const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
                child: RobotController(
                  enabled: _controlsEnabled,
                  onCommand: (cmd) async {
                    if (!_controlsEnabled) return;
                    await svc.sendMotionCommand(cmd);
                  },
                ),
              ),
            ),

            const SizedBox(height: 10),
          ],
        ),
      ),
    );
  }
}
