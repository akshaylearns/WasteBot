enum DeviceStatus { unknown, available, connecting, connected, disconnected }

class DeviceModel {
  final String name;
  final String ip;
  final int port;
  final DeviceStatus status;
  DeviceModel({
    required this.name,
    required this.ip,
    this.port = 5000,
    this.status = DeviceStatus.available,
  });
}
