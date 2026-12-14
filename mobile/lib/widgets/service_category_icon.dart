import 'package:flutter/material.dart';

import '../theme/app_theme.dart';
import '../ui/service_category_meta.dart';

class ServiceCategoryIcon extends StatelessWidget {
  final String? categoryName;
  final double size;

  const ServiceCategoryIcon({
    super.key,
    required this.categoryName,
    this.size = 44,
  });

  @override
  Widget build(BuildContext context) {
    final meta = ServiceCategoryMeta.of(categoryName);
    return Container(
      width: size,
      height: size,
      decoration: BoxDecoration(
        color: RoadResQColors.amber,
        shape: BoxShape.circle,
        boxShadow: [
          BoxShadow(
            color: RoadResQColors.amber.withValues(alpha: 0.28),
            blurRadius: 8,
            offset: const Offset(0, 2),
          ),
        ],
      ),
      child: Icon(
        meta.icon,
        size: size * 0.52,
        color: RoadResQColors.navy,
      ),
    );
  }
}
