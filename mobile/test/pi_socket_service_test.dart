import 'dart:convert';
import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:wastebot_app/services/pi_socket_service.dart';

void main() {
  test('preserves split UTF-8 characters and consecutive status lines', () async {
    final server = await ServerSocket.bind(InternetAddress.loopbackIPv4, 0);
    final service = PiSocketService();
    final accepted = server.first;
    Socket? peer;
    try {
      expect(await service.connect('127.0.0.1', port: server.port), isTrue);
      peer = await accepted;
      final messages = service.messageStream.take(2).toList();
      final bytes = utf8.encode('{"msg":"Pi → app"}\n{"mode":"ACTIVE"}\n');
      final split = bytes.indexOf(0xe2) + 1;
      peer.add(bytes.sublist(0, split));
      await peer.flush();
      await Future<void>.delayed(const Duration(milliseconds: 20));
      peer.add(bytes.sublist(split));
      expect(await messages.timeout(const Duration(seconds: 3)), [
        {'msg': 'Pi → app'}, {'mode': 'ACTIVE'}
      ]);
    } finally {
      peer?.destroy();
      service.dispose();
      await server.close();
    }
  });
}
