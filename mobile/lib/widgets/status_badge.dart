import 'package:flutter/material.dart';

import '../core/theme/app_theme.dart';

class StatusBadge extends StatelessWidget {
  final String status;

  const StatusBadge({super.key, required this.status});

  @override
  Widget build(BuildContext context) {
    final (Color color, IconData icon) = switch (status) {
      'COMPLETED' || 'APPROVED' || 'AVAILABLE' || 'ACCEPTED' => (
          RoadResQColors.success,
          Icons.check_circle_outline,
        ),
      'ON_THE_WAY' || 'WORK_STARTED' || 'PROPOSED' => (
          RoadResQColors.info,
          Icons.directions_car_outlined,
        ),
      'CANCELLED' || 'REJECTED' || 'SUSPENDED' || 'DECLINED' => (
          RoadResQColors.danger,
          Icons.cancel_outlined,
        ),
      _ => (RoadResQColors.neutral, Icons.hourglass_empty),
    };

    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
      decoration: BoxDecoration(
        color: color.withValues(alpha: 0.12),
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: color),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(icon, size: 15, color: color),
          const SizedBox(width: 5),
          Text(
            status,
            style: TextStyle(color: color, fontWeight: FontWeight.w700, fontSize: 12),
          ),
        ],
      ),
    );
  }
}
