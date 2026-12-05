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
  StreamSubscription<Map<String, dynamic>>? _subscription;
  String _mode = '', _material = 'UNKNOWN', _held = 'UNKNOWN', _message = '';
  bool _closed = false, _armReady = false;
  int _nextId = 0;
  int? _pending;
  String? _requested;

  @override
  void initState() {
    super.initState();
    final pi = ref.read(piSocketProvider);
    _subscription = pi.messageStream.listen((data) {
      if (!mounted) return;
      if (data['type'] == 'DISCONNECTED') {
        setState(() {
          _mode = '';
          _armReady = false;
          _closed = false;
          _held = _material = 'UNKNOWN';
          _requested = null;
          _pending = null;
          _message = 'Connection lost';
        });
        return;
      }
      final status = data['type'] == 'STATUS';
      if (!status && (data['type'] != 'ARM_RESULT' || data['id'] != _pending)) {
        return;
      }
      setState(() {
        if (status) {
          _mode = data['mode'] as String;
          if (_requested == _mode ||
              _mode == 'ERROR' ||
              (_requested == 'ACTIVE' &&
                  _mode == 'ARM' &&
                  data['gripped'] == true)) {
            _requested = null;
          }
          if (_mode != 'ARM') _pending = null;
          if ((data['msg'] ?? '').isNotEmpty) _message = data['msg'];
        } else {
          _pending = null;
          _message = data['msg'] ?? '';
        }
        _closed = data['gripped'] ?? _closed;
        _armReady = data['arm_ready'] ?? _armReady;
        _material = data['material'] ?? _material;
        _held = data['held_material'] ?? _held;
      });
    });
    _requested = 'ACTIVE';
    pi.send({'type': 'MODE', 'value': 'ACTIVE'});
  }

  void _switch(String mode) {
    setState(() {
      _requested = mode;
      _message = '';
    });
    ref.read(piSocketProvider).send({'type': 'MODE', 'value': mode});
  }

  void _arm(String action) {
    if (_pending != null || _mode != 'ARM' || !_armReady) return;
    setState(() {
      _pending = ++_nextId;
      _message = 'Waiting for the arm…';
    });
    ref.read(piSocketProvider).send({
      'type': 'ARM',
      'action': action,
      'id': _pending,
    });
  }

  @override
  void dispose() {
    _subscription?.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final armMode = _mode == 'ARM';
    final enabled = _mode.isNotEmpty && _requested == null && _pending == null;
    final canSort = _closed && (_held == 'PAPER' || _held == 'PLASTIC');
    final material = _closed ? _held : _material;
    return Scaffold(
      appBar: AppBar(
        title: Text(armMode ? 'Arm control' : 'Drive control'),
        actions: [
          TextButton(
            onPressed: enabled && !armMode
                ? () => Navigator.pushReplacementNamed(
                    context,
                    StandbyScreen.routeName,
                  )
                : null,
            child: const Text('Standby'),
          ),
          IconButton(
            tooltip: 'Stop & disconnect',
            icon: const Icon(Icons.stop_circle_outlined),
            onPressed: () {
              final pi = ref.read(piSocketProvider);
              pi.send({'type': 'CONTROL', 'action': 'STOP'});
              pi.disconnect();
              Navigator.pushReplacementNamed(context, '/connect');
            },
          ),
        ],
      ),
      body: SafeArea(
        child: Padding(
          padding: const EdgeInsets.all(12),
          child: Column(
            children: [
              Expanded(
                flex: 4,
                child: Stack(
                  alignment: Alignment.center,
                  fit: StackFit.expand,
                  children: [
                    const LiveCameraFeed(),
                    if (armMode)
                      const IgnorePointer(
                        child: Center(
                          child: Icon(Icons.add, color: Colors.white70),
                        ),
                      ),
                  ],
                ),
              ),
              Expanded(
                flex: 5,
                child: SingleChildScrollView(
                  child: Column(
                    children: [
                      ListTile(
                        contentPadding: EdgeInsets.zero,
                        title: Text(
                          _closed
                              ? 'Gripper closed · $material'
                              : 'Detected · $material',
                        ),
                        subtitle: _message.isEmpty ? null : Text(_message),
                        trailing: OutlinedButton(
                          onPressed: enabled && (armMode ? !_closed : _armReady)
                              ? () => _switch(armMode ? 'ACTIVE' : 'ARM')
                              : null,
                          child: Text(armMode ? 'Drive rover' : 'Control arm'),
                        ),
                      ),
                      if (!armMode)
                        RobotController(
                          enabled: enabled && _mode == 'ACTIVE',
                          onCommand: ref
                              .read(robotServiceProvider)
                              .sendMotionCommand,
                        )
                      else
                        Wrap(
                          alignment: WrapAlignment.center,
                          spacing: 10,
                          runSpacing: 8,
                          children: [
                            for (final entry in const {
                              'LEFT': 'Left',
                              'RIGHT': 'Right',
                              'UP': 'Up',
                              'DOWN': 'Down',
                              'GRAB': 'Grab',
                              'RELEASE': 'Release',
                              'DROP': 'Drop in basket',
                            }.entries)
                              ElevatedButton(
                                onPressed:
                                    enabled &&
                                        _armReady &&
                                        (entry.key != 'GRAB' || !_closed) &&
                                        (entry.key != 'DROP' || canSort)
                                    ? () => _arm(entry.key)
                                    : null,
                                child: Text(entry.value),
                              ),
                          ],
                        ),
                    ],
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
