import 'package:flutter/material.dart';

class RoadResQColors {
  static const navy = Color(0xFF0B1F3A);
  static const amber = Color(0xFFFF9F1C);
  static const background = Color(0xFFF6F8FB);
  static const darkBackground = Color(0xFF0A1322);
  static const darkSurface = Color(0xFF132238);
  static const darkCard = Color(0xFF1A2D4A);
  static const success = Color(0xFF198754);
  static const info = Color(0xFF0D6EFD);
  static const neutral = Color(0xFF6C757D);
  static const danger = Color(0xFFDC3545);
}

ThemeData buildRoadResQTheme() {
  return ThemeData(
    useMaterial3: true,
    brightness: Brightness.light,
    scaffoldBackgroundColor: RoadResQColors.background,
    colorScheme: ColorScheme.fromSeed(
      seedColor: RoadResQColors.navy,
      brightness: Brightness.light,
      primary: RoadResQColors.navy,
      secondary: RoadResQColors.amber,
      surface: Colors.white,
    ),
    appBarTheme: const AppBarTheme(
      backgroundColor: RoadResQColors.navy,
      foregroundColor: Colors.white,
      centerTitle: false,
      elevation: 0,
    ),
    cardTheme: CardThemeData(
      color: Colors.white,
      elevation: 1,
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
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
    outlinedButtonTheme: OutlinedButtonThemeData(
      style: OutlinedButton.styleFrom(
        minimumSize: const Size(48, 48),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
      ),
    ),
    inputDecorationTheme: InputDecorationTheme(
      filled: true,
      fillColor: Colors.white,
      border: OutlineInputBorder(borderRadius: BorderRadius.circular(10)),
    ),
    navigationBarTheme: const NavigationBarThemeData(
      backgroundColor: Colors.white,
      indicatorColor: Color(0x33FF9F1C),
      labelBehavior: NavigationDestinationLabelBehavior.alwaysShow,
    ),
  );
}

ThemeData buildRoadResQDarkTheme() {
  return ThemeData(
    useMaterial3: true,
    brightness: Brightness.dark,
    scaffoldBackgroundColor: RoadResQColors.darkBackground,
    colorScheme: ColorScheme.fromSeed(
      seedColor: RoadResQColors.navy,
      brightness: Brightness.dark,
      primary: RoadResQColors.amber,
      secondary: RoadResQColors.amber,
      surface: RoadResQColors.darkSurface,
    ),
    appBarTheme: const AppBarTheme(
      backgroundColor: RoadResQColors.darkSurface,
      foregroundColor: Colors.white,
      centerTitle: false,
      elevation: 0,
    ),
    cardTheme: CardThemeData(
      color: RoadResQColors.darkCard,
      elevation: 1,
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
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
    outlinedButtonTheme: OutlinedButtonThemeData(
      style: OutlinedButton.styleFrom(
        minimumSize: const Size(48, 48),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
      ),
    ),
    inputDecorationTheme: InputDecorationTheme(
      filled: true,
      fillColor: RoadResQColors.darkSurface,
      border: OutlineInputBorder(borderRadius: BorderRadius.circular(10)),
    ),
    navigationBarTheme: const NavigationBarThemeData(
      backgroundColor: RoadResQColors.darkSurface,
      indicatorColor: Color(0x33FF9F1C),
      labelBehavior: NavigationDestinationLabelBehavior.alwaysShow,
    ),
  );
}
