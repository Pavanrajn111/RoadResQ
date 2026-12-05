import 'package:flutter/material.dart';

import '../theme/app_theme.dart';

class StatusMeta {
  final String label;
  final IconData icon;
  final Color color;
  final String nextActionHint;

  const StatusMeta({
    required this.label,
    required this.icon,
    required this.color,
    required this.nextActionHint,
  });
}

class StatusLabels {
  static StatusMeta of(String status) {
    return switch (status) {
      'PENDING' => const StatusMeta(
          label: 'Request submitted',
          icon: Icons.hourglass_top_rounded,
          color: RoadResQColors.neutral,
          nextActionHint: 'Select a matching provider or wait for provider response.',
        ),
      'ACCEPTED' => const StatusMeta(
          label: 'Provider accepted',
          icon: Icons.handshake_outlined,
          color: RoadResQColors.success,
          nextActionHint: 'Provider has accepted. Review quotation if required.',
        ),
      'ON_THE_WAY' => const StatusMeta(
          label: 'Provider is on the way',
          icon: Icons.directions_car_outlined,
          color: RoadResQColors.info,
          nextActionHint: 'Stay in a safe location while the provider heads to you.',
        ),
      'WORK_STARTED' => const StatusMeta(
          label: 'Work started',
          icon: Icons.build_circle_outlined,
          color: RoadResQColors.info,
          nextActionHint: 'Assistance is underway. Confirm completion when done.',
        ),
      'COMPLETED' => const StatusMeta(
          label: 'Service completed',
          icon: Icons.check_circle_outline,
          color: RoadResQColors.success,
          nextActionHint: 'You can leave an honest rating for this service.',
        ),
      'CANCELLED' => const StatusMeta(
          label: 'Request cancelled',
          icon: Icons.cancel_outlined,
          color: RoadResQColors.danger,
          nextActionHint: 'This request is closed. Create a new request if needed.',
        ),
      'OFFERED' => const StatusMeta(
          label: 'Offer sent',
          icon: Icons.schedule_send_outlined,
          color: RoadResQColors.amber,
          nextActionHint: 'Waiting for provider response before window expires.',
        ),
      'REJECTED' || 'DECLINED' => const StatusMeta(
          label: 'Declined',
          icon: Icons.close_rounded,
          color: RoadResQColors.danger,
          nextActionHint: 'Another matching provider can be selected.',
        ),
      'NO_RESPONSE' => const StatusMeta(
          label: 'Response window expired',
          icon: Icons.timer_off_outlined,
          color: RoadResQColors.neutral,
          nextActionHint: 'Select another matching provider.',
        ),
      'PROPOSED' => const StatusMeta(
          label: 'Quotation proposed',
          icon: Icons.receipt_long_outlined,
          color: RoadResQColors.info,
          nextActionHint: 'Review and accept or decline the quotation.',
        ),
      _ => StatusMeta(
          label: status,
          icon: Icons.info_outline,
          color: RoadResQColors.neutral,
          nextActionHint: '',
        ),
    };
  }
}
