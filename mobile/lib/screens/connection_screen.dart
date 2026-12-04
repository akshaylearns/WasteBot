import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../state/app_state.dart';
import '../models/device.dart';
import 'standby_screen.dart';

class ConnectionScreen extends ConsumerStatefulWidget {
  static const routeName = '/connect';
  const ConnectionScreen({super.key});

  @override
  ConsumerState<ConnectionScreen> createState() => _ConnectionScreenState();
}

class _ConnectionScreenState extends ConsumerState<ConnectionScreen> {
  bool _scanning = false;
  bool _connecting = false;
  List<DeviceModel> _devices = [];

  final _ipController = TextEditingController();
  final _portController = TextEditingController(text: '5000');

  Future<void> _scan() async {
    setState(() {
      _scanning = true;
      _devices = [];
    });
    final conn = ref.read(connectionServiceProvider);
    final found = await conn.scanDevices();
    if (mounted) {
      setState(() {
        _devices = found;
        _scanning = false;
      });
    }
  }

  Future<void> _connect(DeviceModel device) async {
    setState(() => _connecting = true);
    final conn = ref.read(connectionServiceProvider);

    // Slight delay to show loading state if needed
    await Future.delayed(const Duration(milliseconds: 100));

    final ok = await conn.connect(device);
    if (!mounted) return;

    setState(() => _connecting = false);

    if (ok) {
      // Navigate to Standby (replace)
      Navigator.of(context).pushReplacementNamed(StandbyScreen.routeName);
    } else {
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(
        content: Text('Failed to connect to ${device.ip}:${device.port}'),
        backgroundColor: Colors.red,
      ));
    }
  }

  void _manualConnect() {
    final ip = _ipController.text.trim();
    final portStr = _portController.text.trim();
    if (ip.isEmpty || portStr.isEmpty) {
      ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('Please enter IP and Port')));
      return;
    }
    final port = int.tryParse(portStr);
    if (port == null) {
      ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('Invalid Port number')));
      return;
    }

    // Create a temporary device model for manual connection
    final device = DeviceModel(name: 'Manual Connection', ip: ip, port: port);
    _connect(device);
  }

  @override
  void dispose() {
    _ipController.dispose();
    _portController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Connect to WasteBot'),
        backgroundColor: Colors.transparent,
        foregroundColor: Colors.black87,
        elevation: 0,
      ),
      body: SingleChildScrollView(
        child: Padding(
          padding: const EdgeInsets.all(16),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Card(
                elevation: 2,
                child: Padding(
                  padding: const EdgeInsets.all(16),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      const Text('Manual Connection', style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold)),
                      const SizedBox(height: 16),
                      TextField(
                        controller: _ipController,
                        decoration: const InputDecoration(
                          labelText: 'IP Address',
                          hintText: 'e.g., 192.168.1.100',
                          border: OutlineInputBorder(),
                          prefixIcon: Icon(Icons.wifi),
                        ),
                        keyboardType: TextInputType.number,
                      ),
                      const SizedBox(height: 16),
                      TextField(
                        controller: _portController,
                        decoration: const InputDecoration(
                          labelText: 'Port',
                          hintText: '5000',
                          border: OutlineInputBorder(),
                          prefixIcon: Icon(Icons.numbers),
                        ),
                        keyboardType: TextInputType.number,
                      ),
                      const SizedBox(height: 24),
                      SizedBox(
                        width: double.infinity,
                        height: 50,
                        child: ElevatedButton(
                          onPressed: _connecting ? null : _manualConnect,
                          style: ElevatedButton.styleFrom(
                            backgroundColor: Theme.of(context).primaryColor,
                            foregroundColor: Colors.white,
                          ),
                          child: _connecting
                              ? const SizedBox(
                                  height: 24,
                                  width: 24,
                                  child: CircularProgressIndicator(color: Colors.white, strokeWidth: 2)
                                )
                              : const Text('Connect', style: TextStyle(fontSize: 16)),
                        ),
                      ),
                    ],
                  ),
                ),
              ),
              const SizedBox(height: 32),
              const Divider(),
              const SizedBox(height: 16),
              const Text('Or scan for devices', style: TextStyle(fontSize: 16, color: Colors.grey)),
              const SizedBox(height: 12),
              ElevatedButton.icon(
                onPressed: (_scanning || _connecting) ? null : _scan,
                icon: _scanning
                    ? const SizedBox(width: 16, height: 16, child: CircularProgressIndicator(strokeWidth: 2))
                    : const Icon(Icons.search),
                label: Text(_scanning ? 'Scanning...' : 'Scan Network'),
                style: ElevatedButton.styleFrom(
                  backgroundColor: Colors.grey[200],
                  foregroundColor: Colors.black87,
                ),
              ),
              const SizedBox(height: 12),
              if (_devices.isNotEmpty) ...[
                const Text('Found Devices:', style: TextStyle(fontWeight: FontWeight.bold)),
                const SizedBox(height: 8),
                ListView.separated(
                  shrinkWrap: true,
                  physics: const NeverScrollableScrollPhysics(),
                  itemCount: _devices.length,
                  separatorBuilder: (_, __) => const Divider(),
                  itemBuilder: (ctx, i) {
                    final d = _devices[i];
                    return ListTile(
                      leading: const Icon(Icons.memory),
                      title: Text(d.name),
                      subtitle: Text('${d.ip}:${d.port}'),
                      trailing: ElevatedButton(
                        onPressed: _connecting ? null : () => _connect(d),
                        child: const Text('Connect'),
                      ),
                    );
                  },
                ),
              ] else if (!_scanning && _devices.isEmpty) ...[
                 // const Center(child: Text('No devices found yet.'))
              ],
            ],
          ),
        ),
      ),
    );
  }
}
