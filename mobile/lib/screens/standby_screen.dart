import 'dart:async';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../state/app_state.dart';
import 'active_mode_screen.dart';

class StandbyScreen extends ConsumerStatefulWidget {
  static const routeName = '/standby';
  const StandbyScreen({super.key});

  @override
  ConsumerState<StandbyScreen> createState() => _StandbyScreenState();
}

class _StandbyScreenState extends ConsumerState<StandbyScreen> {
  StreamSubscription? _msgSub;
  bool _popupShowing = false;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      final pi = ref.read(piSocketProvider);
      pi.send({"type": "MODE", "value": "STANDBY"});

      // Listen for detection messages from the Pi
      _msgSub = pi.messageStream.listen((data) {
        if (!mounted) return;
        if (data['type'] == 'STATUS' && data['msg'] != null) {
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
    double confidence = 0.0;
    if (message.contains('PLASTIC')) {
      wasteType = 'Plastic';
    } else if (message.contains('PAPER')) {
      wasteType = 'Paper';
    }
    final confMatch = RegExp(r'\((\d+\.\d+)\)').firstMatch(message);
    if (confMatch != null) {
      confidence = double.tryParse(confMatch.group(1)!) ?? 0.0;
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
            Text(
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
    return Scaffold(
      appBar: AppBar(
        title: const Text('Standby'),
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
              Navigator.of(context).pushReplacementNamed('/connect');
            },
          ),
          const SizedBox(width: 8),
        ],
      ),
      body: Container(
        width: double.infinity,
        padding: const EdgeInsets.all(16),
        decoration: const BoxDecoration(
          gradient: LinearGradient(
            colors: [Color(0xFFBEEFEA), Color(0xFFDAF7F3)],
            begin: Alignment.topCenter,
            end: Alignment.bottomCenter,
          ),
        ),
        child: Column(
          children: [
            // Header card with mode + activate button
            Card(
              shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
              elevation: 4,
              child: Padding(
                padding: const EdgeInsets.all(14.0),
                child: Row(
                  children: [
                    const Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                      Text('Robot Mode', style: TextStyle(fontSize: 14, color: Colors.black54)),
                      SizedBox(height: 6),
                      Text('Standby', style: TextStyle(fontSize: 18, fontWeight: FontWeight.w700)),
                    ]),
                    const Spacer(),
                    ElevatedButton.icon(
                      onPressed: () {
                        Navigator.of(context).pushReplacementNamed(ActiveModeScreen.routeName);
                      },
                      icon: const Icon(Icons.play_arrow),
                      label: const Text('Activate'),
                    ),
                  ],
                ),
              ),
            ),

            const SizedBox(height: 24),

            // Animated scanning status card
            Expanded(
              child: Center(
                child: Column(
                  mainAxisAlignment: MainAxisAlignment.center,
                  children: [
                    Icon(Icons.radar, size: 80, color: const Color(0xFF2C6B6B).withValues(alpha: 0.7)),
                    const SizedBox(height: 20),
                    const Text(
                      'WasteBot is scanning...',
                      style: TextStyle(
                        fontSize: 20,
                        fontWeight: FontWeight.w600,
                        color: Color(0xFF2C6B6B),
                      ),
                    ),
                    const SizedBox(height: 8),
                    const Text(
                      'A pop-up will appear when waste is classified.',
                      textAlign: TextAlign.center,
                      style: TextStyle(fontSize: 14, color: Colors.black45),
                    ),
                    const SizedBox(height: 32),
                    Container(
                      width: 12,
                      height: 12,
                      decoration: const BoxDecoration(
                        color: Colors.green,
                        shape: BoxShape.circle,
                      ),
                    ),
                  ],
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
