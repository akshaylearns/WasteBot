
import 'dart:async';
import 'dart:io';
import 'package:flutter/foundation.dart';
import '../models/device.dart';
import 'pi_socket_service.dart';

abstract class ConnectionService {
  Future<List<DeviceModel>> scanDevices();
  Future<bool> connect(DeviceModel device);
  Future<void> dispose();
}

class RealConnectionService implements ConnectionService {
  final PiSocketService _socketService;

  RealConnectionService(this._socketService);

  @override
  Future<List<DeviceModel>> scanDevices() async {
    final List<DeviceModel> devices = [];
    debugPrint('Starting network scan...');

    // Common subnets to scan if NetworkInterface fails or is not used
    final subnets = ['192.168.1', '192.168.43', '192.168.137', '192.168.0'];

    try {
      final List<Future<void>> futures = [];

      for (final subnet in subnets) {
          // Scan the full subnet range .1 to .254
          for (int i = 1; i < 255; i++) {
            final String targetIp = '$subnet.$i';
            futures.add(_checkPort(targetIp, 5000).then((isOpen) {
              if (isOpen) {
                debugPrint('Found device at $targetIp');
                devices.add(DeviceModel(
                  name: 'WasteBot Pi ($targetIp)',
                  ip: targetIp,
                  status: DeviceStatus.available,
                ));
              }
            }));
          }
      }

      // Wait for all checks to complete
      await Future.wait(futures);

    } catch (e) {
      debugPrint('Scan Error: $e');
    }

    if (devices.isEmpty) {
        // Fallback for simulator if no real devices found
        devices.add(DeviceModel(name: 'Localhost (Simulator)', ip: '127.0.0.1'));
    }

    return devices;
  }

  Future<bool> _checkPort(String ip, int port) async {
    try {
      final socket = await Socket.connect(ip, port, timeout: const Duration(milliseconds: 200));
      socket.destroy();
      return true;
    } catch (e) {
      return false;
    }
  }

  @override
  Future<bool> connect(DeviceModel device) async {
    return await _socketService.connect(device.ip, port: device.port);
  }

  @override
  Future<void> dispose() async {
    // managed by provider
  }
}
