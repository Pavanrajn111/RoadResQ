import 'package:flutter/material.dart';

import '../core/theme/app_theme.dart';
import '../core/ui/status_labels.dart';

class RequestTimeline extends StatelessWidget {
  final String currentStatus;

  const RequestTimeline({super.key, required this.currentStatus});

  static const _steps = ['PENDING', 'ACCEPTED', 'ON_THE_WAY', 'WORK_STARTED', 'COMPLETED'];

  @override
  Widget build(BuildContext context) {
    if (currentStatus == 'CANCELLED') {
      final meta = StatusLabels.of('CANCELLED');
      return Card(
        child: Padding(
          padding: const EdgeInsets.all(14),
          child: Row(
            children: [
              Icon(meta.icon, color: meta.color),
              const SizedBox(width: 12),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(meta.label, style: TextStyle(fontWeight: FontWeight.w700, color: meta.color)),
                    const SizedBox(height: 2),
                    Text(meta.nextActionHint, style: Theme.of(context).textTheme.bodySmall),
                  ],
                ),
              ),
            ],
          ),
        ),
      );
    }

    final currentIdx = _steps.indexOf(currentStatus);

    return Card(
      child: Padding(
        padding: const EdgeInsets.all(14),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text('Request Progress', style: Theme.of(context).textTheme.titleSmall?.copyWith(fontWeight: FontWeight.w700)),
            const SizedBox(height: 10),
            for (var i = 0; i < _steps.length; i++) _buildStep(context, _steps[i], i, currentIdx),
          ],
        ),
      ),
    );
  }

  Widget _buildStep(BuildContext context, String step, int idx, int currentIdx) {
    final meta = StatusLabels.of(step);
    final isDone = currentIdx >= idx;
    final isCurrent = currentIdx == idx;
    final color = isDone ? (isCurrent ? meta.color : RoadResQColors.success) : RoadResQColors.neutral;

    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 5),
      child: Row(
        children: [
          Icon(isDone ? Icons.check_circle : Icons.radio_button_unchecked, size: 20, color: color),
          const SizedBox(width: 10),
          Icon(meta.icon, size: 18, color: color),
          const SizedBox(width: 8),
          Expanded(
            child: Text(
              meta.label,
              style: TextStyle(
                fontWeight: isCurrent ? FontWeight.w700 : FontWeight.w500,
                color: isDone ? null : RoadResQColors.neutral,
              ),
            ),
          ),
        ],
      ),
    );
  }
}
