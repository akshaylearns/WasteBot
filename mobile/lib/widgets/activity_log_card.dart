import 'package:flutter/material.dart';
import '../models/activity_log.dart';
import 'package:intl/intl.dart';

class ActivityLogCard extends StatelessWidget {
  final List<ActivityLog> logs;
  const ActivityLogCard({super.key, required this.logs});

  @override
  Widget build(BuildContext context) {
    final fmt = DateFormat('HH:mm');
    return Card(
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
      elevation: 4,
      child: Padding(
        padding: const EdgeInsets.all(12),
        child: Column(children: [
          const Align(alignment: Alignment.centerLeft, child: Text('Recent Activity', style: TextStyle(fontWeight: FontWeight.bold))),
          const SizedBox(height: 8),
          SizedBox(
            height: 220, // fixed height inside card so the page layout is stable; the parent scrolls
            child: ListView.separated(
              itemCount: logs.length,
              separatorBuilder: (_, __) => const Divider(),
              itemBuilder: (ctx, i) {
                final l = logs[i];
                return Row(children: [Text(fmt.format(l.time)), const SizedBox(width: 12), Expanded(child: Text(l.message))]);
              },
            ),
          )
        ]),
      ),
    );
  }
}
