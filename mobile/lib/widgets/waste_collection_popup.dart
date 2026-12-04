import 'package:flutter/material.dart';

class WasteCollectionPopup extends StatelessWidget {
  const WasteCollectionPopup({super.key});

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      title: const Text('Waste Detected'),
      content: const Text('Waste detected ahead. Do you want WasteBot to collect it?'),
      actions: [
        TextButton(onPressed: () => Navigator.of(context).pop(false), child: const Text('Cancel')),
        ElevatedButton(onPressed: () => Navigator.of(context).pop(true), child: const Text('Collect')),
      ],
    );
  }
}
