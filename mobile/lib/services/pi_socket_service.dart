import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:flutter/foundation.dart';

class PiSocketService {
  Socket? _socket;
  final _messageController = StreamController<Map<String, dynamic>>.broadcast();
  bool get isConnected => _socket != null;
  String? connectedIp;

  Stream<Map<String, dynamic>> get messageStream => _messageController.stream;

  Future<bool> connect(String ip, {int port = 5000}) async {
    try {
      final socket = await Socket.connect(
        ip,
        port,
        timeout: const Duration(seconds: 3),
      );
      disconnect();
      _socket = socket;
      connectedIp = ip;
      socket
          .cast<List<int>>()
          .transform(utf8.decoder)
          .transform(const LineSplitter())
          .listen(
            (line) {
              if (_socket != socket) return;
              try {
                final data = jsonDecode(line);
                if (data is Map<String, dynamic>) _messageController.add(data);
              } on FormatException catch (error) {
                debugPrint('Invalid robot status: $error');
              }
            },
            onError: (Object error) {
              if (_socket == socket) disconnect();
            },
            onDone: () {
              if (_socket == socket) disconnect();
            },
            cancelOnError: true,
          );
      return true;
    } on SocketException catch (error) {
      debugPrint('Connection failed: $error');
      return false;
    }
  }

  void disconnect() {
    if (_socket != null && !_messageController.isClosed) {
      _messageController.add({'type': 'DISCONNECTED'});
    }
    _socket?.destroy();
    _socket = null;
    connectedIp = null;
  }

  void send(Map<String, dynamic> data) {
    _socket?.writeln(jsonEncode(data));
  }

  void dispose() {
    disconnect();
    _messageController.close();
  }
}
