import 'dart:async';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:wastebot_app/screens/active_mode_screen.dart';
import 'package:wastebot_app/services/pi_socket_service.dart';
import 'package:wastebot_app/state/app_state.dart';

class FakePi extends PiSocketService {
  final incoming = StreamController<Map<String, dynamic>>.broadcast();
  final sent = <Map<String, dynamic>>[];
  @override
  Stream<Map<String, dynamic>> get messageStream => incoming.stream;
  @override
  void send(Map<String, dynamic> data) => sent.add(data);
}

void main() {
  testWidgets(
    'Manual arm actions stay separate from rover controls and drop uses the latched class',
    (tester) async {
      final pi = FakePi();
      addTearDown(pi.incoming.close);
      await tester.pumpWidget(
        ProviderScope(
          overrides: [piSocketProvider.overrideWithValue(pi)],
          child: const MaterialApp(home: ActiveModeScreen()),
        ),
      );
      expect(pi.sent.last, {'type': 'MODE', 'value': 'ACTIVE'});
      pi.incoming.add({'type': 'STATUS', 'mode': 'ACTIVE', 'arm_ready': true});
      await tester.pump();
      await tester.tap(find.text('Control arm'));
      expect(pi.sent.last, {'type': 'MODE', 'value': 'ARM'});
      pi.incoming.add({
        'type': 'STATUS',
        'mode': 'ARM',
        'arm_ready': true,
        'material': 'PAPER',
      });
      await tester.pump();
      for (final text in [
        'Left',
        'Right',
        'Up',
        'Down',
        'Grab',
        'Release',
        'Grab',
        'Drop in basket',
      ]) {
        final isDrop = text == 'Drop in basket';
        final action = isDrop ? 'DROP' : text.toUpperCase();
        final button = find.text(text);
        await tester.ensureVisible(button);
        await tester.tap(button);
        await tester.pump();
        final message = pi.sent.last;
        expect(message['type'], 'ARM');
        expect(message['action'], action);
        expect(message.keys, unorderedEquals(['type', 'action', 'id']));
        expect(
          tester
              .widget<ElevatedButton>(find.widgetWithText(ElevatedButton, text))
              .onPressed,
          isNull,
        );
        final closed = action == 'GRAB';
        pi.incoming.add({
          'type': 'ARM_RESULT',
          'id': message['id'],
          'ok': true,
          'gripped': closed,
          'held_material': closed ? 'PAPER' : 'UNKNOWN',
        });
        await tester.pump();
      }
      expect(
        tester
            .widget<ElevatedButton>(
              find.widgetWithText(ElevatedButton, 'Drop in basket'),
            )
            .onPressed,
        isNull,
      );
      pi.incoming.add({'type': 'DISCONNECTED'});
      await tester.pump();
      expect(find.text('Connection lost'), findsOneWidget);
      expect(
        tester
            .widget<OutlinedButton>(
              find.widgetWithText(OutlinedButton, 'Control arm'),
            )
            .onPressed,
        isNull,
      );
    },
  );
}
