import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'screens/splash_screen.dart';
import 'screens/connection_screen.dart';
import 'screens/standby_screen.dart';
import 'screens/active_mode_screen.dart';

void main() {
  runApp(const ProviderScope(child: WasteBotApp()));
}

class WasteBotApp extends StatelessWidget {
  const WasteBotApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'WasteBot',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        primaryColor: const Color(0xFF2C6B6B),
        scaffoldBackgroundColor: Colors.white,
        fontFamily: 'Roboto',
        elevatedButtonTheme: ElevatedButtonThemeData(
          style: ElevatedButton.styleFrom(
            backgroundColor: const Color(0xFF91D93F),
            shape: RoundedRectangleBorder(
              borderRadius: BorderRadius.circular(18),
            ),
          ),
        ),
      ),
      // Start with the splash (cover) screen
      home: const SplashScreen(),
      routes: {
        ConnectionScreen.routeName: (ctx) => const ConnectionScreen(),
        StandbyScreen.routeName: (ctx) => const StandbyScreen(),
        ActiveModeScreen.routeName: (ctx) => const ActiveModeScreen(),
      },
    );
  }
}
