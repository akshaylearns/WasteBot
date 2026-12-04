
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../services/connection_service.dart';
import '../services/robot_service.dart';
import '../services/pi_socket_service.dart';
import '../models/waste_info.dart';
// Providers
final piSocketProvider = Provider<PiSocketService>((ref) {
  final svc = PiSocketService();
  ref.onDispose(() => svc.dispose());
  return svc;
});

final connectionServiceProvider = Provider<ConnectionService>((ref) {
  final socket = ref.watch(piSocketProvider);
  return RealConnectionService(socket);
});

final robotServiceProvider = Provider<RobotService>((ref) {
  final socket = ref.watch(piSocketProvider);
  return RobotService(socket);
});

final wasteInfoProvider = FutureProvider<WasteInfo>((ref) async {
  final svc = ref.read(robotServiceProvider);
  return svc.fetchWasteInfo();
});
