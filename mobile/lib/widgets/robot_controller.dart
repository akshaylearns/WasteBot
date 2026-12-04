import 'package:flutter/material.dart';

typedef CommandCallback = Future<void> Function(String cmd);

class RobotController extends StatelessWidget {
  final bool enabled;
  final CommandCallback onCommand;

  const RobotController({super.key, required this.enabled, required this.onCommand});

  Widget _button(IconData icon, String cmd) {
    return ElevatedButton(
      onPressed: enabled ? () => onCommand(cmd) : null,
      style: ElevatedButton.styleFrom(
        shape: const CircleBorder(),
        padding: const EdgeInsets.all(14),
        elevation: 4,
      ),
      child: Icon(icon, size: 22),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Column(mainAxisAlignment: MainAxisAlignment.center, children: [
      _button(Icons.keyboard_arrow_up, 'forward'),
      const SizedBox(height: 12),
      Row(mainAxisAlignment: MainAxisAlignment.center, children: [
        _button(Icons.keyboard_arrow_left, 'left'),
        const SizedBox(width: 24),
        _button(Icons.stop, 'stop'),
        const SizedBox(width: 24),
        _button(Icons.keyboard_arrow_right, 'right'),
      ]),
      const SizedBox(height: 12),
      _button(Icons.keyboard_arrow_down, 'back'),
    ]);
  }
}
