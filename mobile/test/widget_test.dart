import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:wastebot_app/main.dart';

void main() {
  testWidgets('Splash opens the robot connection screen', (tester) async {
    await tester.pumpWidget(const ProviderScope(child: WasteBotApp()));
    expect(find.text('Your Urban Recycling Assistant'), findsOneWidget);
    await tester.pump(const Duration(seconds: 5));
    await tester.pumpAndSettle();
    expect(find.text('Manual Connection'), findsOneWidget);
    expect(find.text('Connect'), findsOneWidget);
  });
}
