import '../models/waste_info.dart';
import 'pi_socket_service.dart';

class RobotService {
  final PiSocketService _socket;
  final WasteInfo _wasteInfo = WasteInfo(plastic: 0, paper: 0);

  RobotService(this._socket);

  Future<WasteInfo> fetchWasteInfo() async => _wasteInfo;

  Future<void> sendMotionCommand(String command) async {
    const actions = {
      'up': 'FORWARD', 'forward': 'FORWARD',
      'down': 'BACKWARD', 'back': 'BACKWARD',
      'left': 'LEFT', 'right': 'RIGHT', 'stop': 'STOP',
    };
    _socket.send({'type': 'CONTROL', 'action': actions[command] ?? 'STOP'});
  }

  // The single-controller protocol has no app-initiated pick command.
  Future<bool> startCollection() async => false;
}
