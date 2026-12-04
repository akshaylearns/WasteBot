import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_mjpeg/flutter_mjpeg.dart';
import '../state/app_state.dart';

class LiveCameraFeed extends ConsumerWidget {
  const LiveCameraFeed({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final piSocket = ref.watch(piSocketProvider);
    final isConnected = piSocket.isConnected;
    final ip = piSocket.connectedIp;

    return ClipRRect(
      borderRadius: BorderRadius.circular(12),
      child: Container(
        color: Colors.black,
        alignment: Alignment.center,
        child: (!isConnected || ip == null)
            ? const Column(
                mainAxisAlignment: MainAxisAlignment.center,
                children: [
                  Icon(Icons.videocam_off, size: 64, color: Colors.grey),
                  SizedBox(height: 8),
                  Text('Camera Unavailable (Not Connected)',
                      style: TextStyle(color: Colors.white54)),
                ],
              )
            : Stack(
                fit: StackFit.expand,
                children: [
                  Mjpeg(
                    // Key forces a full widget rebuild (new HTTP connection) if IP changes
                    key: ValueKey('mjpeg_$ip'),
                    isLive: true,
                    stream: 'http://$ip:5001/video_feed',
                    error: (context, error, stack) {
                      // Error shown only if the stream is truly unreachable
                      return Column(
                        mainAxisAlignment: MainAxisAlignment.center,
                        children: [
                          const Icon(Icons.signal_wifi_statusbar_connected_no_internet_4,
                              size: 48, color: Colors.orange),
                          const SizedBox(height: 8),
                          const Text(
                            'Cannot reach video stream.\nMake sure the Pi is running.',
                            textAlign: TextAlign.center,
                            style: TextStyle(color: Colors.orange),
                          ),
                          const SizedBox(height: 4),
                          Text('http://$ip:5001/video_feed',
                              style: const TextStyle(color: Colors.white38, fontSize: 11)),
                        ],
                      );
                    },
                  ),
                  // Small "LIVE" badge in corner
                  Positioned(
                    top: 8,
                    left: 8,
                    child: Container(
                      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                      decoration: BoxDecoration(
                        color: Colors.red.withValues(alpha: 0.85),
                        borderRadius: BorderRadius.circular(6),
                      ),
                      child: const Row(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          Icon(Icons.fiber_manual_record, color: Colors.white, size: 10),
                          SizedBox(width: 4),
                          Text('LIVE', style: TextStyle(color: Colors.white, fontSize: 11, fontWeight: FontWeight.bold)),
                        ],
                      ),
                    ),
                  ),
                ],
              ),
      ),
    );
  }
}
