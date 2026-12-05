import 'package:flutter/material.dart';

class RoadResQColors {
  static const navy = Color(0xFF0B1F3A);
  static const amber = Color(0xFFFF9F1C);
  static const background = Color(0xFFF6F8FB);
  static const success = Color(0xFF198754);
  static const info = Color(0xFF0D6EFD);
  static const neutral = Color(0xFF6C757D);
  static const danger = Color(0xFFDC3545);
}

ThemeData buildRoadResQTheme() {
  return ThemeData(
    useMaterial3: true,
    scaffoldBackgroundColor: RoadResQColors.background,
    colorScheme: ColorScheme.fromSeed(
      seedColor: RoadResQColors.navy,
      primary: RoadResQColors.navy,
      secondary: RoadResQColors.amber,
      surface: Colors.white,
    ),
    appBarTheme: const AppBarTheme(
      backgroundColor: RoadResQColors.navy,
      foregroundColor: Colors.white,
      centerTitle: false,
    ),
    elevatedButtonTheme: ElevatedButtonThemeData(
      style: ElevatedButton.styleFrom(
        backgroundColor: RoadResQColors.amber,
        foregroundColor: RoadResQColors.navy,
        minimumSize: const Size(double.infinity, 48),
        textStyle: const TextStyle(fontWeight: FontWeight.w700, fontSize: 16),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
      ),
    ),
    inputDecorationTheme: InputDecorationTheme(
      filled: true,
      fillColor: Colors.white,
      border: OutlineInputBorder(borderRadius: BorderRadius.circular(10)),
    ),
  );
}
