import 'package:flutter/material.dart';

class ServiceCategoryMeta {
  final IconData icon;
  final String shortDescription;

  const ServiceCategoryMeta({
    required this.icon,
    required this.shortDescription,
  });

  static ServiceCategoryMeta of(String? categoryName) {
    final normalized = (categoryName ?? '').trim().toLowerCase();
    if (_matchesAny(normalized, ['puncture', 'tyre', 'tire', 'flat'])) {
      return const ServiceCategoryMeta(
        icon: Icons.tire_repair_rounded,
        shortDescription: 'Tyre puncture & spare wheel help',
      );
    }
    if (_matchesAny(normalized, ['battery', 'jump', 'charge'])) {
      return const ServiceCategoryMeta(
        icon: Icons.battery_charging_full_rounded,
        shortDescription: 'Jump-start & battery check',
      );
    }
    if (_matchesAny(normalized, ['mechanic', 'repair', 'engine', 'breakdown'])) {
      return const ServiceCategoryMeta(
        icon: Icons.build_rounded,
        shortDescription: 'On-spot mechanical inspection',
      );
    }
    if (_matchesAny(normalized, ['tow', 'recovery', 'flatbed'])) {
      return const ServiceCategoryMeta(
        icon: Icons.local_shipping_rounded,
        shortDescription: 'Vehicle towing to nearest garage',
      );
    }
    if (_matchesAny(normalized, ['fuel', 'petrol', 'diesel', 'gas'])) {
      return const ServiceCategoryMeta(
        icon: Icons.local_gas_station_rounded,
        shortDescription: 'Emergency fuel delivery',
      );
    }
    return const ServiceCategoryMeta(
      icon: Icons.miscellaneous_services_rounded,
      shortDescription: 'Roadside assistance service',
    );
  }

  static IconData vehicleIcon(String? vehicleType) {
    final v = (vehicleType ?? '').trim().toUpperCase();
    if (v == 'TWO_WHEELER') return Icons.two_wheeler_rounded;
    return Icons.directions_car_rounded;
  }

  static bool _matchesAny(String value, List<String> keywords) {
    for (final kw in keywords) {
      if (value.contains(kw)) return true;
    }
    return false;
  }
}
