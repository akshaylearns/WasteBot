import 'package:flutter/material.dart';
import '../models/device.dart';

class DeviceTile extends StatelessWidget {
  final DeviceModel device;
  final VoidCallback onTap;

  const DeviceTile({
    super.key,
    required this.device,
    required this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    final isPrimary = device.ip == '192.168.1.102'; // demo highlight matching your design
    return Material(
      color: isPrimary ? const Color(0xFF91D93F) : Colors.white,
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
      elevation: isPrimary ? 2 : 0,
      child: InkWell(
        onTap: onTap,
        borderRadius: BorderRadius.circular(12),
        child: Container(
          padding: const EdgeInsets.symmetric(vertical: 14, horizontal: 14),
          child: Row(
            children: [
              CircleAvatar(
                radius: 18,
                backgroundColor: isPrimary ? Colors.white : const Color(0xFFEEF2F5),
                child: Icon(Icons.memory, color: isPrimary ? const Color(0xFF91D93F) : Colors.black54),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      device.name,
                      style: TextStyle(
                        fontWeight: FontWeight.w700,
                        color: isPrimary ? Colors.white : Colors.black87,
                      ),
                    ),
                    const SizedBox(height: 4),
                    Text(device.ip, style: TextStyle(color: isPrimary ? Colors.white70 : Colors.black54)),
                  ],
                ),
              ),
              Icon(Icons.chevron_right, color: isPrimary ? Colors.white : Colors.black54),
            ],
          ),
        ),
      ),
    );
  }
}
