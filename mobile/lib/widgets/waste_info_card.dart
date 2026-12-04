import 'package:flutter/material.dart';
import '../models/waste_info.dart';

class WasteInfoCard extends StatelessWidget {
  final WasteInfo info;
  const WasteInfoCard({super.key, required this.info});

  @override
  Widget build(BuildContext context) {
    Widget tile(String label, int count) {
      return Expanded(
        child: Column(
          children: [
            Text(label, style: const TextStyle(fontWeight: FontWeight.w700)),
            const SizedBox(height: 6),
            CircleAvatar(radius: 22, backgroundColor: Colors.white, child: Text(count.toString(), style: const TextStyle(fontWeight: FontWeight.bold))),
          ],
        ),
      );
    }

    return Card(
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
      elevation: 4,
      child: Padding(padding: const EdgeInsets.all(14), child: Row(children: [tile('Plastic', info.plastic), tile('Paper', info.paper)])),
    );
  }
}
