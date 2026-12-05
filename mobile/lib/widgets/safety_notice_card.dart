import 'package:flutter/material.dart';

import '../core/theme/app_theme.dart';

class SafetyNoticeCard extends StatelessWidget {
  const SafetyNoticeCard({super.key});

  @override
  Widget build(BuildContext context) {
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(
        color: const Color(0xFFFFF4E0),
        border: const Border(
          left: BorderSide(color: RoadResQColors.amber, width: 4),
        ),
        borderRadius: BorderRadius.circular(8),
      ),
      child: const Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(Icons.info_outline, color: RoadResQColors.navy),
          SizedBox(width: 10),
          Expanded(
            child: Text(
              'Safety Notice: RoadResQ is NOT an emergency service. '
              'In immediate danger or a medical/police/fire emergency, contact local emergency services. '
              'No live GPS tracking, guaranteed ETA, or online payments in v1. Prices shown are estimates.',
              style: TextStyle(color: RoadResQColors.navy, fontSize: 13),
            ),
          ),
        ],
      ),
    );
  }
}
